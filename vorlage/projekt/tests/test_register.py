"""Register: nur wörtlich Belegtes wird übernommen, spätere Angaben ersetzen frühere, nichts geht verloren."""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "netz"))
import netz, register


def s(i, text, zeit, **k):
    return dict(id=i, klasse="massgeblich", art="nachricht", titel="", text=text, ort=i, zeit=zeit, eltern="chat:r", **k)


DATEN = [dict(id="chat:r", klasse="massgeblich", art="kanal", titel="Kanal", text="", ort="chat:r", zeit="2026-01-01", behaelter=True, fluss=True),
         s("chat:1", "Alex ist zuständig für den Messstand.", "2026-01-02"),
         s("chat:2", "Mittagessen um zwölf?", "2026-01-03"),
         s("chat:3", "Ab heute übernimmt Kim den Messstand.", "2026-03-02")]


def modell(text):
    if text.startswith(register.LESEN):
        stellen = text[len(register.LESEN):]
        a = [{"art": "verantwortung", "gegenstand": "Messstand", "inhalt": w, "id": i, "zitat": z}
             for w, i, z in (("Alex", "chat:1", "Alex ist zuständig"), ("Kim", "chat:3", "übernimmt Kim")) if i in stellen]
        a.append({"art": "verantwortung", "gegenstand": "Erfunden", "inhalt": "Niemand", "id": "chat:2", "zitat": "steht da nicht"})
        return {"angaben": a}
    return {"eintraege": [{"bestehend": None, "gegenstand": "Messstand", "art": "verantwortung", "angaben": ["A0", "A1"], "gilt": "A1", "stand": "gilt"}]}


class Register(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        p = Path(self.tmp.name)
        (p / "d").mkdir()
        (p / "team.json").write_text(json.dumps({"rohdaten": {"chat": str(p / "d")}, "freigabe": ["chat"]}), encoding="utf-8")
        for k, v in {"PROJEKT": p, "SPEICHER": p / ".netz", "HIER": p, "lade_adapter": lambda q: mock.Mock(lies=lambda o: iter(DATEN))}.items():
            f = mock.patch.object(netz, k, v)
            f.start()
            self.addCleanup(f.stop)
        with mock.patch("builtins.print"):
            netz.baue()
        self.db = netz.oeffne_db()
        self.addCleanup(self.db.close)

    def test_spaetere_uebergabe_gilt_und_erfundenes_faellt_weg(self):
        d = register.auffrischen(self.db, modell, netz.config())
        self.assertEqual(len(d["eintraege"]), 1)
        text = register.zeige("messstand")
        self.assertIn("Messstand: Kim (2026-03-02, chat:3)", text)
        self.assertIn("auch: 2026-01-02 Alex", text)
        self.assertNotIn("Niemand", text)

    def test_zweiter_lauf_liest_nichts_neu(self):
        register.auffrischen(self.db, modell, netz.config())
        register.auffrischen(self.db, lambda t: self.fail("unnötiger Aufruf"), netz.config())

    def test_gescheiterter_aufruf_und_vergessene_angaben_gehen_nicht_verloren(self):
        register.auffrischen(self.db, lambda t: None, netz.config())
        self.assertIn("leer", register.zeige())
        d = register.auffrischen(self.db, lambda t: modell(t) if t.startswith(register.LESEN) else {}, netz.config())
        self.assertEqual(len(d["eintraege"]), 2)


if __name__ == "__main__":
    unittest.main()
