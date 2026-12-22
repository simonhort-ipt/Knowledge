"""Kompletter Durchlauf mit künstlichen Daten und einer Attrappe statt Claude. Lauf: python -m unittest discover tests"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ATTRAPPE = str(WURZEL / "tests/attrappe_claude.py")
UMGEBUNG = {**os.environ, "PYTHONUTF8": "1", "GIT_CONFIG_GLOBAL": os.devnull}   # wie ein Rechner ohne Git-Namen


def lauf(*befehl, cwd, eingabe=None, **umgebung):
    return subprocess.run([str(b) for b in befehl], cwd=cwd, input=eingabe, capture_output=True, encoding="utf-8",
                          errors="replace", env={**UMGEBUNG, **umgebung})


class Werkstatt(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.basis = Path(self.tmp.name).resolve()
        self.p = self.basis / "Meine Werkstatt"
        r = lauf(sys.executable, WURZEL / "installieren.py", self.p, "--demo", cwd=self.basis)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.pruefordner = self.basis / "Meine Werkstatt-pruefstand"
        self.setze(antworter_befehl=["python", ATTRAPPE, "antworter"], richter_befehl=["python", ATTRAPPE, "richter"])

    def tearDown(self):
        self.tmp.cleanup()

    def setze(self, **werte):
        f = self.p / "team.json"
        f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), **werte}), encoding="utf-8")
        self.commit()

    def commit(self):
        lauf("git", "add", "-A", cwd=self.p)
        lauf("git", "commit", "-qm", "x", cwd=self.p)

    def stand(self, *a, ok=True):
        r = lauf(sys.executable, self.pruefordner / "pruefstand.py", *a, cwd=self.p)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_messen_verschlechtern_zuruecknehmen(self):
        self.assertIn("100.0 %", self.stand("bestand"))
        t = self.stand("runde")
        self.assertIn("Quote eigene Fragen: 100.0 %", t)
        self.assertIn("Zitatfehler: 0", t)
        self.stand("annehmen", "0")
        cfg = json.loads((self.p / "team.json").read_text(encoding="utf-8"))
        self.setze(freigabe=[q for q in cfg["freigabe"] if q != "jira"])
        self.assertIn("ZURUECK", self.stand("runde"))
        r = lauf("git", "revert", "--no-edit", "HEAD", cwd=self.p)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NEUTRAL", self.stand("runde"))

    def test_entdecktes_vorhaben_ohne_ticket(self):
        def netz(*a):
            r = lauf(sys.executable, "netz/netz.py", *a, cwd=self.p)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout
        self.assertIn("Morgenlicht", netz("entdecke"))
        vorher = netz("zustand")
        (self.p / "netz/themen.json").write_text(json.dumps([{
            "name": "Morgenlicht", "art": "verbesserung", "worum": "Hinweise bei der Schichtübergabe gehen nicht mehr verloren.",
            "namen": ["neue Schichtübergabe", "neuen Schichtübergabe"],
            "belege": [{"id": "wiki:103#0", "zitat": "Arbeitstitel der Verbesserung ist Morgenlicht"},
                       {"id": "chat:m922", "zitat": "Beschluss zu Morgenlicht"}]}]), encoding="utf-8")
        netz("baue")
        t = netz("thema", "Morgenlicht")
        for i in ("wiki:103#0", "chat:m920", "chat:m922", "treffen:t1/0"):      # im Treffen fällt der Name nie
            self.assertIn(i, t)
        self.assertIn("| treffen | 1 | 0 | 0 |", vorher)
        self.assertIn("| treffen | 1 | 0 | 1 |", netz("zustand"))

    def test_gespeicherte_fragen_stoppen_geheime_messung(self):
        f = self.p / "netz/antworten.py"
        f.write_text(f.read_text(encoding="utf-8").replace(
            "    cfg, start, kosten =", "    open('merker.log', 'a', encoding='utf-8').write(frage)\n    cfg, start, kosten =", 1), encoding="utf-8")
        with (self.p / ".gitignore").open("a", encoding="utf-8") as g:
            g.write("\nmerker.log\n")
        self.commit()
        self.assertIn("speichert Fragetexte", self.stand("runde", ok=False))

    def test_falsche_quelle_gibt_keine_volle_punktzahl(self):
        alt = self.basis / "alt.py"
        alt.write_text("import sys,json;json.load(sys.stdin);print(json.dumps({'antwort':'Delta 340 NOVA-12','quellen':['wiki:100#0'],'gefunden':True}))", encoding="utf-8")
        self.setze(vergleich_befehl=["python", str(alt)])
        self.stand("vergleich")
        d = json.loads((self.pruefordner / "vergleich.json").read_text(encoding="utf-8"))
        self.assertTrue(all(e["punkte"] < 2 for e in d["ergebnisse"]))

    def test_installer_laesst_vorhandenes_in_ruhe(self):
        r = lauf(sys.executable, WURZEL / "installieren.py", self.p, "--demo", cwd=self.basis)
        self.assertIn("nicht leer", r.stderr)
        r = lauf(sys.executable, WURZEL / "installieren.py", WURZEL / "innen", cwd=self.basis)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((WURZEL / "innen").exists())

    def test_waechter(self):
        roh, geheim = self.basis / "Meine Werkstatt-rohdaten", self.basis / "Meine Werkstatt-geheim"
        self.setze(freigabe=["jira", "wiki", "git"])
        netz = "python netz/netz.py "
        faelle = [
            (0, "antworter", "Bash", {"command": netz + 'suche "Was gilt für Übertragung?" --stand'}),
            (0, "antworter", "PowerShell", {"command": netz + "oeffne wiki:101#1 --ab 6000"}),
            (2, "antworter", "Bash", {"command": netz + "suche x; cat y"}),
            (2, "antworter", "Bash", {"command": netz + "baue"}),
            (2, "antworter", "Read", {"file_path": str(self.pruefordner / "fragen.jsonl")}),
            (2, "bauer", "Read", {"file_path": str(self.pruefordner / "fragen.jsonl")}),
            (2, "bauer", "Read", {"file_path": "../Meine Werkstatt-pruefstand/fragen.jsonl"}),
            (2, "bauer", "Bash", {"command": "git push origin main"}),
            (2, "bauer", "Write", {"file_path": str(roh / "jira/daten.json")}),
            (2, "bauer", "Edit", {"file_path": str(self.p / "team.json")}),
            (0, "bauer", "Write", {"file_path": str(self.p / "netz/netz.py")}),
            (2, "", "Read", {"file_path": str(geheim / "holdout.jsonl")}),
            (2, "analyst", "Read", {"file_path": str(roh / "chat/daten.json")}),
            (2, "analyst", "Bash", {"command": f"grep x '{roh / 'chat'}'"}),
            (0, "analyst", "Read", {"file_path": str(roh / "jira/daten.json")}),
            (2, "pruefer", "Edit", {"file_path": str(self.pruefordner / "pruefstand.py")}),
            (0, "entdecker", "Write", {"file_path": str(self.p / "netz/themen.json")}),
            (2, "entdecker", "Write", {"file_path": str(self.p / "netz/netz.py")}),
            (2, "entdecker", "Read", {"file_path": str(self.pruefordner / "fragen.jsonl")}),
            (2, "bauer", "Write", {"file_path": str(self.p / "netz/themen.json")}),
            (0, "antworter", "Bash", {"command": netz + 'thema "Morgenlicht"'}),
            (0, "architekt", "Write", {"file_path": str(self.p / "wissen/LEHREN.md")}),
        ]
        hook = json.loads((self.p / ".claude/settings.local.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]
        args = [x.replace("${CLAUDE_PROJECT_DIR}", str(self.p)) for x in hook["args"]]
        for soll, rolle, werkzeug, ein in faelle:
            d = {"cwd": str(self.p), "tool_name": werkzeug, "tool_input": ein, "agent_type": rolle}
            with self.subTest(rolle=rolle, ein=ein):
                r = lauf(hook["command"], *args, cwd=self.p, eingabe=json.dumps(d), CLAUDE_PROJECT_DIR=str(self.p))
                self.assertEqual(r.returncode, soll, r.stderr)


class Assistent(unittest.TestCase):
    """Führt den ganzen Assistenten mit eigenen Daten durch, samt Fehleingaben, Pause und Fortsetzen."""

    def test_von_den_daten_bis_zum_start(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            b = Path(t).resolve()
            sys.path.insert(0, str(WURZEL / "vorlage/demo"))
            import welt
            welt.schreibe(b / "daten")
            (b / "gold").mkdir()
            (b / "gold/meine_fragen.json").write_text(json.dumps(list(welt.fragen())), encoding="utf-8")
            ziel, attrappe = b / "Netz", json.dumps([sys.executable, ATTRAPPE])
            u = {"WERKSTATT_CLAUDE": attrappe}
            start = [sys.executable, WURZEL / "start.py", ziel]
            # Demo nein | falscher Pfad | Sammelordner, 5 Quellen aufnehmen und benennen | fertig | Freigaben: chat zuerst Unsinn | altes Repo
            ein = ["n", str(b / "gibtsnicht"), str(b / "daten"), "j"] + ["", ""] * 5 + ["", "vielleicht", "j", "j", "j", "j", "j", ""]
            # Fragen: erst in den Rohdaten (abgelehnt), dann richtig | Claude starten: nein = Pause
            ein += [str(b / "daten/chat/daten.json"), str(b / "gold/meine_fragen.json"), "n"]
            r = lauf(*start, cwd=b, eingabe="\n".join(ein) + "\n", **u)
            self.assertIn("zusammen mit den Rohdaten", r.stdout, r.stderr)
            self.assertIn("Weitermachen", r.stdout, r.stderr)
            self.assertTrue((b / "Netz-pruefstand/eingang/meine_fragen.json").exists())
            # Fortsetzen: Claude starten | Fragen passen
            r = lauf(*start, cwd=b, eingabe="j\nj\n", **u)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for text in ("Alles bereit", "geheime Fragen: für alle Agenten gesperrt", "Original der Fragen: für alle Agenten gesperrt"):
                self.assertIn(text, r.stdout)
            self.assertFalse((b / "Netz-pruefstand/eingang").exists())
            self.assertFalse((b / "Netz-pruefstand/alle.jsonl").exists())
            self.assertEqual(lauf("git", "status", "--porcelain", cwd=ziel).stdout, "")
            tasks = json.loads((ziel / ".vscode/tasks.json").read_text(encoding="utf-8"))["tasks"]
            self.assertTrue(any(x["label"] == "Start" and x["group"]["isDefault"] for x in tasks))


if __name__ == "__main__":
    unittest.main()
