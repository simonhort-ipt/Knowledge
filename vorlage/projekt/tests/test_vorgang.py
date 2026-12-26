"""Gleiches erkennen ohne gemeinsame Nummer, rechnen, lernen."""
import contextlib, io, json, os, sys, tempfile, unittest, warnings
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "netz"))
import netz, vorgang


def s(i, art, titel, text, zeit="2026-03-02", **k):
    return dict(id=i, klasse="massgeblich", art=art, titel=titel, text=text, ort=i, zeit=zeit, **k)


DATEN = {
    "chat": [s("chat:r", "kanal", "Kanal Technik", "", behaelter=True, fluss=True),
             s("chat:1", "nachricht", "", "Der Dichtungsprüfstand blockiert seit Montag die Nachtläufe, die Kalibrierung hängt ewig.", eltern="chat:r"),
             s("chat:2", "nachricht", "", "Mittagessen heute um zwölf in der Kantine?", zeit="2026-03-09", eltern="chat:r")],
    "jira": [s("jira:NOVA-1", "ticket", "Kalibrierung am Dichtungsprüfstand hängt", "Seit Montag blockiert die Kalibrierung die Nachtläufe am Dichtungsprüfstand.", schluessel=["NOVA-1"]),
             s("jira:NOVA-2", "ticket", "Neue Farben im Bericht", "Der Bericht soll freundlicher aussehen, Farben anpassen.", schluessel=["NOVA-2"])],
    "code": [s("code:pr7", "pr", "Zeitlimit der Kalibrierung", "Behebt NOVA-1, neues Zeitlimit.")],
    "bau": [s(f"bau:{n}", "build", f"Nachtlauf {n}", "ok", zeit=f"2026-0{1 + n // 5}-1{n % 5}T10:00:00",
              verbindungen=[["code:pr7", "baut"]] if n == 9 else [],
              felder={"agent": "geraet" if n % 2 else "cloud", "start": f"2026-01-01T10:{n:02}:00", "ende": f"2026-01-01T1{1 + n % 2}:{n:02}:00", "wartezeit_min": n * 10})
            for n in range(10)],
}


class Ausgabe(io.StringIO):
    def reconfigure(self, **k):
        pass


class Vorgang(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.p = Path(cls.tmp.name)
        (cls.p / "d").mkdir()
        (cls.p / "team.json").write_text(json.dumps({"rohdaten": {q: str(cls.p / "d") for q in DATEN}, "freigabe": list(DATEN)}), encoding="utf-8")
        cls.flicken = [mock.patch.object(netz, k, v) for k, v in {"PROJEKT": cls.p, "SPEICHER": cls.p / ".netz", "HIER": cls.p,
                       "lade_adapter": lambda q: mock.Mock(lies=lambda o: iter(DATEN[q]))}.items()]
        for f in cls.flicken:
            f.start()
        cls.ruf("baue")

    @classmethod
    def tearDownClass(cls):
        for f in cls.flicken:
            f.stop()
        cls.tmp.cleanup()

    def setUp(self):
        (self.p / "gelernt.json").unlink(missing_ok=True)

    @classmethod
    def ruf(cls, *a, ein=""):
        aus = Ausgabe()
        warnings.simplefilter("ignore", ResourceWarning)     # offene Datenbanken melden sich sonst mitten in der Ausgabe
        with mock.patch.object(sys, "argv", ["netz.py", *a]), mock.patch.object(sys, "stdin", io.StringIO(ein)), contextlib.redirect_stdout(aus), \
                contextlib.redirect_stderr(aus):
            try:
                netz.main()
            except SystemExit:
                pass
        return aus.getvalue()

    def test_chat_findet_ticket_ohne_nummer(self):
        t = self.ruf("verwandt", "chat:1")
        self.assertIn("jira:NOVA-1", t)
        self.assertNotIn("jira:NOVA-2", t)
        self.assertNotIn("chat:2", t)

    def test_vorgang_geht_ueber_alle_quellen(self):
        t = self.ruf("vorgang", "jira:NOVA-1")
        for i in ("chat:1", "code:pr7", "bau:9"):         # ähnlich, genannt, und über den PR zum Build
            self.assertIn(i, t)
        self.assertNotIn("bau:3", t)
        self.assertIn("FEST: nennt NOVA-1", t)

    def test_gelerntes_gilt_sofort_und_kann_widerrufen_werden(self):
        paar = {"von": "jira:NOVA-2", "nach": "code:pr7", "gleich": True, "grund": "Beide gehören zum Umbau"}
        self.assertNotIn("code:pr7", self.ruf("vorgang", "jira:NOVA-2"))
        self.assertIn("1 neue", self.ruf("merke", ein=json.dumps([paar])))
        self.assertIn("0 neue", self.ruf("merke", ein=json.dumps([paar])))
        self.assertIn("GEPRÜFT", self.ruf("vorgang", "jira:NOVA-2"))
        self.ruf("merke", ein=json.dumps([{**paar, "gleich": False}, {**paar, "von": "chat:1", "nach": "jira:NOVA-1", "gleich": False}]))
        self.assertNotIn("code:pr7", self.ruf("vorgang", "jira:NOVA-2"))
        self.assertNotIn("jira:NOVA-1", self.ruf("verwandt", "chat:1"))

    def test_gelernt_wird_nur_gelesenes(self):
        db, v = netz.oeffne_db(), [{"von": "chat:1", "nach": "NOVA-1", "grund": "gleiche Störung am Prüfstand"}, {"von": "chat:1", "nach": "jira:NOVA-2", "grund": "nie geöffnet, nur geraten"},
                                   {"von": "chat:1", "nach": "gibtsnicht", "grund": "ausgedacht und falsch"}, {"von": "chat:1"}, "Unsinn"]
        self.assertEqual([(g["von"], g["nach"]) for g in vorgang.pruefe_verbindungen(db, v, ["chat:1", "jira:NOVA-1"])], [("chat:1", "jira:NOVA-1")])
        self.assertEqual(vorgang.pruefe_verbindungen(db, None, []), [])
        db.close()

    def test_rechnen(self):
        t = self.ruf("rechne", "--quelle", "bau", "--von-feld", "start", "--bis-feld", "ende", "--gruppe", "agent")
        self.assertIn("geraet: Anzahl 5, Summe 600, Median 120", t)
        self.assertIn("cloud: Anzahl 5, Summe 300, Median 60", t)
        self.assertIn("Gesamt: Anzahl 10, Summe 450, Median 45, Mittel 45, 90 % bis 80, größter 90", self.ruf("rechne", "--quelle", "bau", "--wert", "wartezeit_min"))
        self.assertIn("2026-01: Anzahl 5", self.ruf("rechne", "--quelle", "bau", "--wert", "wartezeit_min", "--gruppe", "monat"))
        self.assertIn("FEHLER", self.ruf("rechne", "--quelle", "bau"))
        self.assertIn("wartezeit_min (100%)", self.ruf("felder", "--quelle", "bau"))

    def test_sql_liest_frei_und_aendert_nichts(self):
        t = self.ruf("sql", "SELECT agent, count(*) n, median(wartezeit_min) m, median(minuten(start, ende)) d FROM bau_build GROUP BY agent ORDER BY agent")
        self.assertIn("cloud | 5 | 40 | 60", t)
        self.assertIn("geraet | 5 | 50 | 120", t)
        self.assertIn("code:pr7", self.ruf("sql", "SELECT v.b FROM jira_ticket t JOIN verbunden v ON v.a=t.id"))
        for boese in ("DELETE FROM satz", "ATTACH 'x.db' AS x", "PRAGMA writable_schema=1", "SELECT load_extension('x')", "SELECT 1; DROP TABLE satz", "CREATE TABLE x(y)"):
            self.assertIn("FEHLER", self.ruf("sql", boese), boese)
        self.assertIn("bau_build", self.ruf("sql", "SELECT x FROM gibtsnicht"))

    def test_abgleich_nimmt_den_neuesten_nachweis(self):
        t = self.ruf("abgleich", "--quelle", "code", "--zeige", "titel", "--dazu", "build", "--dazu-feld", "agent")
        self.assertIn("Zeitlimit der Kalibrierung | build geraet: 1", t)
        self.assertIn("kein build: 2", self.ruf("abgleich", "--quelle", "jira", "--zeige", "projekt", "--dazu", "build", "--dazu-feld", "agent"))

    def test_rechnung_ist_ein_beleg(self):
        log = self.p / "log.jsonl"
        log.unlink(missing_ok=True)
        with mock.patch.dict(os.environ, NETZ_PROTOKOLL=str(log)):
            k = self.ruf("rechne", "--quelle", "bau", "--wert", "wartezeit_min").splitlines()[0]
        beleg = lambda z: netz.pruefe_antwort({"gefunden": True, "belege": [{"id": k, "zitat": z}]}, log)
        self.assertEqual(beleg("45"), [])
        self.assertTrue(beleg("46"))


if __name__ == "__main__":
    unittest.main()
