"""Grundverhalten des Netzes. Lauf: python -m unittest discover tests"""
import contextlib, io, json, os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "netz"))
import netz

A, B, C = {"name": "Kim Lang", "mail": "kim@x.invalid"}, {"name": "Kim Lang", "mail": "kim2@x.invalid"}, {"name": "Udo Süß", "mail": "udo@x.invalid"}
DATEN = {
    "jira": [
        dict(id="jira:AB-1", klasse="massgeblich", art="ticket", titel="Pumpe", text="Alt", ort="a", zeit="2026-01-01", autor=C, projekt="AB",
             schluessel=["AB-1", "https://t.invalid/AB-1"], felder={"team": "Rot", "marken": ["x", "y"]}),
        dict(id="jira:AB-1/k", klasse="diskussion", art="kommentar", text="Lang " * 2000 + "Ende", ort="b", zeit="2026-01-02", eltern="jira:AB-1"),
        dict(id="jira:AB-12", klasse="massgeblich", art="ticket", titel="Zwölf", text="", ort="c", zeit="2026-01-03", verbindungen=[["AB-1", "blockiert"]]),
        dict(id="falsch", klasse="massgeblich", art="ticket", text="x", ort="d")],
    "chat": [
        dict(id="chat:k", klasse="massgeblich", art="kanal", titel="Kanal", text="", ort="k", behaelter=True),
        dict(id="chat:1", eltern="chat:k", klasse="diskussion", art="nachricht", text="Siehe https://t.invalid/AB-1?x=2 und AB-99, nicht UTF-8", ort="e", zeit="2026-03-01T10:00:00+02:00", autor=A),
        dict(id="chat:2", eltern="chat:k", klasse="diskussion", art="nachricht", text="Pumpe geprüft", ort="f", zeit="2026-03-02", autor=B),
        dict(id="chat:3", eltern="chat:k", klasse="diskussion", art="nachricht", text="Pumpen ok", ort="g", zeit="2026-03-03", autor={"name": "Lang, Kim"}),
        dict(id="chat:4", eltern="chat:k", klasse="diskussion", art="nachricht", text="ok", ort="h", zeit="2026-03-04", autor={"name": "Süß, Udo"})]}


class Netz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.alt = netz.PROJEKT, netz.SPEICHER, netz.lade_adapter
        netz.PROJEKT, netz.SPEICHER = t, t / ".netz"
        (t / "team.json").write_text(json.dumps({"rohdaten": {q: "." for q in DATEN}, "freigabe": list(DATEN)}), encoding="utf-8")
        netz.lade_adapter = lambda q: type("M", (), {"lies": staticmethod(lambda o: [dict(x) for x in DATEN[q]])})
        with contextlib.redirect_stdout(io.StringIO()):
            netz.baue()
        cls.db, cls.log = netz.oeffne_db(), t / "log"

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        netz.PROJEKT, netz.SPEICHER, netz.lade_adapter = cls.alt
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
            with contextlib.redirect_stdout(aus), contextlib.redirect_stderr(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")):
                netz.main()
        finally:
            sys.argv = alt
        aus.seek(0)
        return aus.read()

    def kanten(self, von):
        return {(k["art"], k["nach"]) for k in self.db.execute("SELECT * FROM kante WHERE von=? AND sicher=1", (von,))}

    def test_verbindungen_aus_adresse_und_feld(self):
        self.assertIn(("verlinkt", "jira:AB-1"), self.kanten("chat:1"))
        self.assertIn(("blockiert", "jira:AB-1"), self.kanten("jira:AB-12"))

    def test_verweis_ins_leere_nur_bei_bekanntem_projekt(self):
        self.assertEqual([z["wort"] for z in self.db.execute("SELECT wort FROM offen")], ["AB-99"])

    def test_gleicher_name_wird_nicht_vermischt(self):
        self.assertIn(("verfasst", "person:?kim lang"), self.kanten("chat:3"))
        self.assertIn(("verfasst", "person:udo@x.invalid"), self.kanten("chat:4"))

    def test_verlauf_um_eine_nachricht(self):
        t = self.ruf("oeffne", "chat:2", "--umfeld", "1")
        self.assertTrue(t.index("chat:1") < t.index("chat:2") < t.index("chat:3"))
        self.assertNotIn("chat:4", t)

    def test_behaelter_zaehlt_nicht_als_verknuepfung(self):
        self.assertIn("| chat | 4 | 1 | 0 | 3 | 0 |", self.ruf("zustand"))

    def test_vertragsbruch_wird_gezaehlt(self):
        self.assertEqual(self.db.execute("SELECT sum(anzahl) FROM abgelehnt").fetchone()[0], 1)

    def test_zaehlen_mit_geerbtem_feld_und_liste(self):
        self.assertIn("Anzahl: 2\n", self.ruf("zaehle", "--feld", "team=rot"))
        self.assertIn("Anzahl: 2\n", self.ruf("zaehle", "--feld", "marken=y"))
        self.assertIn("Anzahl: 1\n", self.ruf("zaehle", "--quelle", "chat", "--bis", "2026-03-01"))

    def test_suche_findet_beugung(self):
        t = self.ruf("suche", "Pumpe")
        self.assertIn("chat:3", t)
        self.assertIn("jira:AB-1 ", t)

    def pruefe(self, belege, **k):
        return netz.pruefe_antwort({"gefunden": True, "belege": belege, **k}, self.log)

    def test_beleg_muss_gelesen_und_woertlich_sein(self):
        b = [{"id": "chat:2", "zitat": "Pumpe geprüft"}]
        self.assertIn("nicht geöffnet", self.pruefe(b)[0])
        self.ruf("oeffne", "chat:2")
        self.assertEqual(self.pruefe(b), [])
        self.assertIn("nicht im gelesenen", self.pruefe([{"id": "chat:2", "zitat": "Pumpe defekt"}])[0])
        self.assertEqual(self.pruefe([]), ["Antwort ohne Beleg"])

    def test_vollstaendig_heisst_bis_zum_ende(self):
        self.ruf("oeffne", "AB-1", "--teile")
        b = [{"id": "jira:AB-1", "zitat": "Pumpe"}]
        self.assertIn("nicht ganz gelesen", self.pruefe(b, vollstaendig_geprueft=["AB-1"])[0])
        self.assertTrue(self.pruefe([{"id": "jira:AB-1/k", "zitat": "Ende"}]))
        self.ruf("oeffne", "AB-1", "--teile", "--ab", "6000")
        self.assertEqual(self.pruefe(b + [{"id": "jira:AB-1/k", "zitat": "Ende"}], vollstaendig_geprueft=["AB-1"]), [])

    def test_zahl_nur_aus_zaehlung(self):
        k = self.ruf("zaehle", "--art", "nachricht").split("\n")[0]
        self.assertEqual(self.pruefe([{"id": k, "zitat": "4"}]), [])
        self.assertTrue(self.pruefe([{"id": k, "zitat": "5"}]))

    def test_nicht_gefunden_braucht_suchen(self):
        leer = {"gefunden": False, "belege": []}
        self.assertTrue(netz.pruefe_antwort(leer, self.log))
        self.ruf("suche", "Budget")
        self.ruf("suche", "Kosten")
        self.assertEqual(netz.pruefe_antwort(leer, self.log), [])


if __name__ == "__main__":
    unittest.main()
