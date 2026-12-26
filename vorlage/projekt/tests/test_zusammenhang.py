"""Nachrichten werden über ihren Zusammenhang gefunden, zählen und belegen aber nur mit dem eigenen Text."""
import argparse, contextlib, io, json, os, re, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "netz"))
import netz


def chat(i, name):
    return dict(id=f"chat:{i}", klasse="diskussion", art="kanal", titel=name, text="", ort=i, behaelter=True, fluss=True)


def nachricht(i, wo, zeit, text, auf=None):
    return dict(id=f"chat:{i}", eltern=f"chat:{wo}", klasse="diskussion", art="nachricht", text=text, ort=i, zeit=f"2026-03-{zeit}:00Z",
                autor={"name": f"Person {i}", "mail": f"{i}@x.invalid"}, verbindungen=[[f"chat:{auf}", "antwort_auf"]] if auf else [])


DATEN = [
    chat("a", "Kanal Werkstatt"), chat("b", "Kanal Flur"),
    nachricht("frage", "a", "02T10:00", "Wo ist die Zentrifuge mit dem Deckel?"),
    nachricht("antwort", "a", "02T10:20", "steht im Keller"),
    nachricht("spaeter", "a", "02T10:51", "Mittag?"),                                 # 31 Minuten nach der Antwort
    nachricht("bezug", "a", "05T09:00", "hab ich weggeräumt", auf="frage"),
    # gleiches Alter wie die Antwort und gleich viele Begriffe, aber im eigenen, langen Text
    nachricht("eigen", "b", "02T10:20", "Zentrifuge und Deckel " + "sind hier nur am Rande erwähnt, es geht um ganz andere Dinge " * 30),
    nachricht("eigen1", "b", "03T10:20", "Zentrifuge " + "ist hier nur am Rande erwähnt, es geht um ganz andere Dinge " * 30),
    nachricht("fremd", "b", "04T10:00", "Alles ruhig heute")]


class Zusammenhang(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.alt = netz.PROJEKT, netz.SPEICHER, netz.HIER, netz.lade_adapter
        netz.PROJEKT, netz.SPEICHER, netz.HIER = t, t / ".netz", t
        netz.lade_adapter = lambda q: type("M", (), {"lies": staticmethod(lambda o: [dict(x) for x in DATEN])})
        (t / "team.json").write_text(json.dumps({"rohdaten": {"chat": "."}, "freigabe": ["chat"]}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            netz.baue()
        cls.db, cls.log = netz.oeffne_db(), t / "log"

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        netz.PROJEKT, netz.SPEICHER, netz.HIER, netz.lade_adapter = cls.alt
        with contextlib.suppress(OSError):
            cls.tmp.cleanup()

    def setUp(self):
        self.log.unlink(missing_ok=True)
        os.environ["NETZ_PROTOKOLL"] = str(self.log)

    def tearDown(self):
        os.environ.pop("NETZ_PROTOKOLL", None)

    def ruf(self, *a):
        alt, sys.argv = sys.argv, ["netz.py", *a]
        aus = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        try:
            with contextlib.redirect_stdout(aus):
                netz.main()
        finally:
            sys.argv = alt
        aus.seek(0)
        return aus.read()

    def suche(self, *a):
        return re.findall(r"^chat:(\S+)  \[.*\]  (.*)", self.ruf("suche", *a), re.M)

    def umfeld(self, i):
        return tuple(self.db.execute("SELECT bezug, davor, sammelstelle FROM zusammenhang WHERE rowid=(SELECT nr FROM satz WHERE id=?)", (f"chat:{i}",)).fetchone())

    def test_antwort_ohne_themenwort_wird_gefunden(self):
        t = dict(self.suche("Zentrifuge Deckel"))
        self.assertEqual(t["antwort"], "0/2 Begriffe, 2 im Zusammenhang")
        self.assertIn("bezug", t)                            # Tage später, aber ausdrücklich beantwortet
        self.assertNotIn("fremd", t)

    def test_was_als_zusammenhang_gilt(self):
        self.assertEqual(self.umfeld("antwort"), ("", "Wo ist die Zentrifuge mit dem Deckel?", "Kanal Werkstatt"))
        self.assertEqual(self.umfeld("spaeter")[1], "")      # zu lange her
        self.assertEqual(self.umfeld("bezug")[:2], ("Wo ist die Zentrifuge mit dem Deckel?", ""))

    def test_name_des_kanals_hilft_nur_schwach(self):
        t = self.suche("Werkstatt Keller")
        self.assertIn(("antwort", "1/2 Begriffe, 1 im Zusammenhang"), t[:2])     # gleichauf mit eigenen Einzeltreffern, nicht davor

    def test_eigener_text_steht_vor_zusammenhang(self):
        for frage in ("Zentrifuge Deckel", "Zentrifuge", "Zentrifuge Deckel Budget"):
            for stand in ((), ("--stand",)):
                r = [i for i, _ in self.suche(frage, *stand)]
                self.assertLess(r.index("eigen"), r.index("antwort"), (frage, stand))

    def test_zaehlen_kennt_nur_den_eigenen_text(self):
        self.assertIn("Anzahl: 3\n", self.ruf("zaehle", "--art", "nachricht", "--text", "Zentrifuge"))
        self.assertIn("Anzahl: 0\n", self.ruf("zaehle", "--art", "nachricht", "--text", "Werkstatt"))

    def test_zusammenhang_ist_kein_beleg(self):
        self.ruf("oeffne", "chat:antwort")
        pruefe = lambda z: netz.pruefe_antwort({"gefunden": True, "belege": [{"id": "chat:antwort", "zitat": z}]}, self.log)
        self.assertEqual(pruefe("steht im Keller"), [])
        for z in ("Wo ist die Zentrifuge", "Kanal Werkstatt"):
            self.assertIn("nicht im gelesenen", pruefe(z)[0])

    def test_keine_verbindung_aus_zeitlicher_naehe(self):
        k = {(z["von"], z["nach"], z["art"]) for z in self.db.execute("SELECT * FROM kante WHERE art NOT IN ('teil_von', 'verfasst', 'beteiligt')")}
        self.assertEqual(k, {("chat:bezug", "chat:frage", "antwort_auf")})


class Rangfolge(unittest.TestCase):
    def test_seltenes_wort_schlaegt_haeufige(self):
        """Aus dem Vergleich mit fremden Daten: Zwei Allerweltswörter standen vor dem einen, auf das es ankam."""
        with tempfile.TemporaryDirectory() as t:
            alt, netz.PROJEKT, netz.SPEICHER = (netz.PROJEKT, netz.SPEICHER), Path(t), Path(t) / ".netz"
            try:
                (Path(t) / "daten").mkdir()
                (Path(t) / "team.json").write_text(json.dumps({"rohdaten": {"wiki": str(Path(t) / "daten")}, "freigabe": ["wiki"]}), encoding="utf-8")
                saetze = [{"id": f"wiki:{n}", "klasse": "massgeblich", "art": "seite", "ort": str(n), "titel": f"Seite {n}", "text": x} for n, x in enumerate(
                    ["Ein Problem im Dienst."] * 5 + ["Das Zertifikat läuft im Mai ab."] + ["Noch ein Problem im Dienst."] * 5)]
                echt, netz.lade_adapter = netz.lade_adapter, lambda q: type("A", (), {"lies": staticmethod(lambda o: iter(saetze))})
                aus = io.StringIO()
                with contextlib.redirect_stdout(aus):
                    netz.baue()
                    db = netz.oeffne_db()
                    netz.suche(db, argparse.Namespace(befehl="suche", anfrage="Problem Dienst Zertifikat", stand=False, limit=6, **dict.fromkeys(
                        ("quelle", "art", "projekt", "autor", "von", "bis", "text", "angelegt_von", "angelegt_bis", "feld"))))
                    db.close()
                self.assertEqual(re.findall(r"^wiki:(\d)  ", aus.getvalue(), re.M)[0], "5", aus.getvalue())
            finally:
                netz.lade_adapter = echt
                netz.PROJEKT, netz.SPEICHER = alt


if __name__ == "__main__":
    unittest.main()
