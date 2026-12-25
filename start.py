#!/usr/bin/env python3
"""Führt dich Schritt für Schritt von den Daten bis zum Start. Jederzeit abbrechbar: Neu gestartet geht es dort weiter.

  python start.py            fragt alles ab
  python start.py --daten PFAD --fragen PFAD     nur die beiden Pfade angeben, der Rest läuft fast von selbst
  python start.py ORDNER     Einrichtung in diesem Projekt fortsetzen
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
MINDEST = (2, 1, 234) if os.name == "nt" else (2, 1, 224)
HEIKEL = re.compile(r"chat|teams|mail|outlook|kalender|calendar|termin|meeting|transk|transcript|person|recap|notiz|note|nachricht|message|slack|kontakt|copilot|aufzeichn|recording", re.I)
VERGEBEN = {"person", "zaehlung", "con", "aux", "nul", "prn"}


class Stopp(Exception):
    pass


def frage(text, vorgabe=""):
    try:
        a = input(f"{text}{f' [{vorgabe}]' if vorgabe else ''}: ").strip()
    except EOFError:
        raise Stopp("Eingabe beendet.")
    return a or vorgabe


def ja(text, vorgabe=None):
    while True:
        a = frage(f"{text} (j/n)", {True: "j", False: "n"}.get(vorgabe, "")).casefold()
        if a in ("j", "ja", "n", "nein"):
            return a[0] == "j"


def pfad(text, leer_ok=False, datei_ok=False):
    while True:
        a = frage(text).strip("\"'")
        if not a and leer_ok:
            return None
        p = Path(a).expanduser().resolve()
        if a and (p.is_dir() or (datei_ok and p.is_file())):
            return p
        print("  Das finde ich nicht. Tipp: Ordner aus dem Explorer oder Finder ins Terminal ziehen.")


def in_(p, ordner):
    return p == ordner or ordner in p.parents


def titel(n, text):
    print(f"\n=== Schritt {n} von 6: {text} ===\n")


def lies(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def schreib(p, d):
    p.write_text("{\n" + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()) + "\n}\n", encoding="utf-8")


def claude():
    if os.environ.get("WERKSTATT_CLAUDE"):                  # nur für die Tests
        return json.loads(os.environ["WERKSTATT_CLAUDE"])
    c = shutil.which("claude")
    return [c] if c else None


class Einrichtung:
    def __init__(self, ziel, daten=None, fragen=None, altes_repo=None):
        self.ziel, self.p_daten, self.p_fragen, self.p_alt = ziel, daten, fragen, altes_repo
        self.pruef, self.geheim = (ziel.parent / f"{ziel.name}-{x}" for x in ("pruefstand", "geheim"))
        self.eingang, self.team = self.pruef / "eingang", ziel / "team.json"

    def lauf(self, *befehl):
        return subprocess.run([str(b) for b in befehl], cwd=self.ziel, capture_output=True, encoding="utf-8", errors="replace",
                              env={**os.environ, "PYTHONUTF8": "1"})

    def python(self, *a):
        r = self.lauf(sys.executable, *a)
        return r.returncode == 0, (r.stdout + r.stderr).strip()

    def stand(self, *a):
        return self.python(self.pruef / "pruefstand.py", *a)

    # ---------- 2. Projekt ----------
    def anlegen(self, demo):
        r = subprocess.run([sys.executable, str(HIER / "installieren.py"), str(self.ziel), *(["--demo"] if demo else [])],
                           capture_output=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
        if r.returncode:
            raise Stopp(r.stderr.strip() or r.stdout.strip())
        print(f"Angelegt: {self.ziel}")

    # ---------- 3. Daten ----------
    def daten(self):
        cfg = lies(self.team)
        if cfg["rohdaten"]:
            orte = [Path(p).resolve() for p in cfg["rohdaten"].values()]
            if self.p_daten and not any(in_(o, self.p_daten) for o in orte):
                raise Stopp("Dieses Projekt arbeitet schon mit anderen Daten, vielleicht der Demo. Nimm für deine Daten einen neuen Projektordner:\n"
                            f'python "{HIER / "start.py"}" "{self.ziel}-eigene" --daten "{self.p_daten}"' + (f' --fragen "{self.p_fragen}"' if self.p_fragen else ""))
            print("Schon angegeben: " + ", ".join(cfg["rohdaten"]))
            eltern = [o.parent for o in orte]
            neu = sorted(x.name for e in {e for e in eltern if eltern.count(e) > 1} for x in e.iterdir()
                         if x.is_dir() and not x.name.startswith(".") and x not in orte)
            if neu:
                print("Diese Ordner gehören zu keiner Quelle und werden nicht gelesen: " + ", ".join(neu[:10])
                      + "\nNeue Exporte bitte in den Ordner ihrer Quelle legen.")
            return
        if self.p_daten:
            return self.daten_aus_pfad(cfg)
        print("Gib mir die Ordner mit deinen Rohdaten. Sie bleiben, wo sie sind, und werden nur gelesen.\n"
              "Du kannst jede Quelle einzeln angeben oder einen Sammelordner mit Unterordnern.\n")
        quellen = {}
        while True:
            p = pfad("Pfad zum Datenordner" + (", leer = fertig" if quellen else ""), leer_ok=bool(quellen))
            if p is None:
                break
            if in_(p, self.ziel) or in_(self.ziel, p):
                print("  Dieser Ordner überschneidet sich mit dem neuen Projekt. Bitte nur die reinen Daten angeben.")
                continue
            unter = sorted(x for x in p.iterdir() if x.is_dir() and not x.name.startswith("."))
            if len(unter) > 1:
                print("  Unterordner: " + ", ".join(x.name for x in unter))
            einzeln = len(unter) > 1 and ja("  Ist jeder Unterordner eine eigene Quelle?", True)
            for x in unter if einzeln else [p]:
                if x in quellen.values():
                    continue
                if einzeln and not ja(f"  {x.name} aufnehmen?", True):
                    continue
                name = re.sub(r"[^a-z0-9]+", "_", x.name.casefold()).strip("_") or "quelle"
                while True:
                    name = frage(f"  Kurzname für {x.name}", name).casefold()
                    if re.fullmatch(r"[a-z][a-z0-9_]{0,30}", name) and name not in quellen and name not in VERGEBEN:
                        break
                    print("  Bitte nur Kleinbuchstaben, Ziffern und _, noch nicht vergeben.")
                    name = "quelle"
                quellen[name] = x
        print("\nFreigabe: Freigegebene Inhalte werden von Claude verarbeitet. Bei Chats, Mails, Terminen und Transkripten\n"
              "brauchst du dafür die Zustimmung von IT und Datenschutz. Ohne Freigabe bleibt die Quelle gesperrt.\n")
        frei = [q for q in quellen if ja(f"  {q}: für Claude freigegeben?", False if HEIKEL.search(q) else None)]
        if not frei:
            raise Stopp("Ohne freigegebene Quelle geht es nicht weiter. Starte neu, sobald eine geklärt ist.")
        alt = pfad("\nPfad zum alten Repo, hilft beim Verstehen der Formate (leer = keins)", leer_ok=True)
        cfg.update(rohdaten={q: str(p) for q, p in quellen.items()}, freigabe=frei, altes_repo=str(alt) if alt else "")
        schreib(self.team, cfg)

    def daten_aus_pfad(self, cfg):
        """Ein Sammelordner: Quellen selbst erkennen, danach nur noch die Freigabe erfragen."""
        p = self.p_daten
        if in_(p, self.ziel) or in_(self.ziel, p):
            raise Stopp("Der Datenordner überschneidet sich mit dem neuen Projekt.")
        inhalt = [x for x in sorted(p.iterdir()) if not x.name.startswith(".")]
        unter, quellen = [x for x in inhalt if x.is_dir()], {}
        for x in unter if len(unter) > 1 else [p]:
            name = basis = re.sub(r"^[^a-z]+", "", re.sub(r"[^a-z0-9]+", "_", x.name.casefold()).strip("_"))[:28] or "quelle"
            n = 2
            while name in quellen or name in VERGEBEN:
                name, n = f"{basis}_{n}", n + 1
            quellen[name] = x
        print("Erkannte Quellen:")
        for q, x in quellen.items():
            print(f"  {q:<20} {'heikel ' if HEIKEL.search(q) else '       '} {x}")
        lose = [x.name for x in inhalt if x.is_file()]
        if len(unter) > 1 and lose:
            print("  Nicht dabei, weil sie lose im Ordner liegen: " + ", ".join(lose[:10]) + (" ..." if len(lose) > 10 else ""))
        vorschlag = [q for q in quellen if not HEIKEL.search(q)]
        print("\nFreigabe: Freigegebene Inhalte verarbeitet Claude. Für heikle Quellen (Chats, Mails, Termine, Transkripte, Notizen)\n"
              "brauchst du die Zustimmung von IT und Datenschutz. Alles andere bleibt für jeden Agenten gesperrt.")
        while True:
            a = frage("Freigeben (Kurznamen mit Komma, alle, oder: alle außer x, y)", ", ".join(vorschlag)).casefold()
            ausser = re.match(r"alle au(?:ß|ss)er\s+(.+)", a)
            weg = [x.strip() for x in ausser[1].split(",") if x.strip()] if ausser else []
            if [x for x in weg if x not in quellen]:
                print("  Unbekannt: " + ", ".join(x for x in weg if x not in quellen))
                continue
            frei = [q for q in quellen if q not in weg] if a == "alle" or ausser else list(dict.fromkeys(x.strip() for x in a.split(",") if x.strip()))
            fremd = [x for x in frei if x not in quellen]
            if frei and not fremd:
                break
            print("  " + (f"Unbekannt: {', '.join(fremd)}" if fremd else "Bitte mindestens eine Quelle nennen."))
        cfg.update(rohdaten={q: str(x) for q, x in quellen.items()}, freigabe=frei, altes_repo=str(self.p_alt) if self.p_alt else "")
        schreib(self.team, cfg)
        print("Freigegeben: " + ", ".join(frei) + ". Gesperrt: " + (", ".join(q for q in quellen if q not in frei) or "keine"))

    # ---------- 4. Fragen ----------
    def fragen(self):
        if (self.pruef / "fragen.jsonl").exists() or (self.eingang.exists() and any(self.eingang.iterdir())):
            print("Fragen liegen schon im geschützten Ordner.")
            return
        cfg = lies(self.team)
        roh = [Path(p) for p in cfg["rohdaten"].values()]
        print("Gib mir deine Testfragen mit Musterantworten, mindestens 8. Datei oder Ordner, Format egal.\n"
              "Ich lege eine Kopie in einen geschützten Ordner und sperre das Original für die Agenten.\n")
        while True:
            p, self.p_fragen = self.p_fragen or pfad("Pfad zu den Fragen", datei_ok=True), None
            if any(in_(p, r) or in_(r, p) for r in roh):
                print("  Die Fragen liegen zusammen mit den Rohdaten. Dort könnten die Agenten sie finden. Bitte erst trennen.")
            elif in_(p, self.ziel) or in_(self.ziel, p):
                print("  Die Fragen überschneiden sich mit dem neuen Projekt. Bitte an einen anderen Ort legen.")
            else:
                break
        cfg["gesperrte_orte"] = [str(p)]                    # erst sperren, dann kopieren
        schreib(self.team, cfg)
        self.eingang.mkdir(parents=True, exist_ok=True)
        if p.is_dir():
            shutil.copytree(p, self.eingang / p.name, ignore=shutil.ignore_patterns(".git"))
        else:
            shutil.copyfile(p, self.eingang / p.name)
        print("Übernommen und gesperrt.")

    # ---------- 5. Anschließen ----------
    def fehler(self):
        """Prüft den Anschluss ohne Modell. Gibt den ersten Fehler zurück oder None."""
        cfg = lies(self.team)
        for q in cfg["freigabe"]:
            if not (self.ziel / "netz/adapter" / f"{q}.py").exists():
                return f"Adapter fehlt: netz/adapter/{q}.py"
        ok, t = self.python("netz/netz.py", "baue")
        if not ok:
            return "Netz lässt sich nicht bauen: " + t[-600:]
        if not t.endswith("abgelehnt 0"):
            return "Datensätze wurden abgelehnt, Gründe zeigt: python netz/netz.py zustand. " + t
        if not cfg.get("rohbestand_befehl"):
            return "rohbestand_befehl fehlt in team.json"
        ok, t = self.stand("bestand")
        if not ok:
            return t[-600:]
        m = re.search(r"Abdeckung gesamt: ([\d.]+) %", t)
        if not m or float(m[1]) < 99:
            return "Nicht alle Rohdaten sind im Netz. Siehe wissen/BESTAND.md. " + (m[0] if m else "")
        return None

    def fehler_fragen(self):
        if (self.pruef / "fragen.jsonl").exists():
            return None
        ok, t = self.stand("teilen", self.pruef / "alle.jsonl", "--nur-pruefen")
        return None if ok else t[-1500:]

    def sitzung(self, rolle, skill, fehler):
        """Öffnet Claude in einer Rolle, die nur ihren Teil sieht."""
        vorher = {k: lies(self.team).get(k) for k in ("rohdaten", "freigabe", "gesperrte_orte")}
        umg = {**os.environ, "PYTHONUTF8": "1"}
        if rolle == "einrichter":                          # auch eigene Skripte kommen nicht an die Fragen
            umg.update(NETZ_SPERRE=str(self.ziel), PYTHONPATH=str(self.ziel / ".claude/sperre"))
        subprocess.run([*claude(), "--agent", rolle, "--strict-mcp-config", f"/{skill} Offener Punkt laut Prüfung: " + fehler.replace("\n", " ")],
                       cwd=self.ziel, env=umg)
        if vorher != {k: lies(self.team).get(k) for k in vorher}:
            schreib(self.team, {**lies(self.team), **vorher})
            print("Pfade und Freigaben wurden verändert, ich habe sie zurückgesetzt.")
        print("\nIch prüfe das Ergebnis ...")

    def anschliessen(self):
        fehler = self.fehler()
        while fehler:
            print("Jetzt übernimmt Claude: Es liest die Formate und schließt die Daten an. Deine Fragen sieht diese Session nicht.\n"
                  "Beim ersten Mal bitte bestätigen, dass du dem Ordner vertraust. Am Ende gibst du /exit ein,\n"
                  "dann geht es hier von selbst weiter.\n\nOffen: " + fehler + "\n")
            if not ja("Claude jetzt starten?", True):
                raise Stopp("Pausiert.")
            self.sitzung("einrichter", "einrichten", fehler)
            fehler = self.fehler()
        ok, t = self.python("netz/netz.py", "zustand")
        print("Daten angeschlossen. " + (re.search(r"Vernetzt: .*", t) or [""])[0] + "\nEin niedriger Wert ist am Anfang normal, er steigt mit den Themen, die der Entdecker findet.")
        liegen = re.search(r"Dateien, die kein Adapter liest: (\d+)", t)
        if liegen:
            print(f"Achtung: {liegen[1]} Dateien liest niemand. Bei Bildern und Anhängen ist das in Ordnung, bei neuen Exporten nicht. Liste: python netz/netz.py zustand")
        fehler = self.fehler_fragen()
        while fehler:
            print("\nJetzt bereitet eine zweite, getrennte Session deine Fragen auf. Sie zeigt dir nur unklare Fälle und eine Stichprobe.\n\nOffen: " + fehler + "\n")
            if not ja("Claude jetzt starten?", True):
                raise Stopp("Pausiert.")
            self.sitzung("aufbereiter", "fragen-aufbereiten", fehler)
            fehler = self.fehler_fragen()
        if not (self.pruef / "fragen.jsonl").exists():
            n = [json.loads(z) for z in (self.pruef / "alle.jsonl").read_text(encoding="utf-8-sig").splitlines() if z.strip()]
            print(f"\n{len(n)} Fragen sind aufbereitet, davon {sum(not x.get('quellen') and x.get('beantwortbar', True) for x in n)} ohne "
                  "festgelegte Quelle.\nEin Viertel ziehe ich jetzt zufällig als geheim. Kein Agent erfährt, welche das sind.")
            if not ja("Hast du Pflichtfakten und Quellen mit Claude durchgesehen, und passt alles?", None):
                raise Stopp(f"Pausiert. Ansehen kannst du sie in {self.pruef / 'alle.jsonl'}.")
            ok, t = self.stand("teilen", self.pruef / "alle.jsonl")
            if not ok:
                raise Stopp(t)
            print(t)
        if self.eingang.exists():                           # enthält alle Fragen, also auch die geheimen
            ziel = self.geheim / "eingang"
            shutil.rmtree(ziel, ignore_errors=True)
            shutil.move(str(self.eingang), str(ziel))

    # ---------- 6. Prüfen ----------
    def zugriff(self):
        """Probiert für jede Rolle echte Zugriffe durch den Wächter aus."""
        cfg = lies(self.team)
        hook = lies(self.ziel / ".claude/settings.local.json")["hooks"]["PreToolUse"][-1]["hooks"][0]
        args = [x.replace("${CLAUDE_PROJECT_DIR}", str(self.ziel)) for x in hook["args"]]
        orte = {"geheime Fragen": (self.geheim / "holdout.jsonl", ()),
                "Übungsfragen": (self.pruef / "fragen.jsonl", ("pruefer", "analyst", "fragensteller", "aufbereiter")),
                "Rohdaten, freigegeben": (Path(cfg["rohdaten"][cfg["freigabe"][0]]) / "x",
                                          ("pruefer", "analyst", "entdecker", "bauer", "architekt", "fragensteller", "gegenpruefer", "einrichter", "aufbereiter"))}
        for q in set(cfg["rohdaten"]) - set(cfg["freigabe"]):
            orte[f"Rohdaten {q}, gesperrt"] = (Path(cfg["rohdaten"][q]) / "x", ())
        for o in cfg.get("gesperrte_orte", []):
            orte["Original der Fragen"] = (Path(o), ())
        rollen, gut = ("architekt", "pruefer", "analyst", "entdecker", "bauer", "fragensteller", "gegenpruefer", "antworter", "einrichter", "aufbereiter"), True
        for name, (ort, duerfen) in orte.items():
            for r in rollen:
                d = {"cwd": str(self.ziel), "tool_name": "Read", "tool_input": {"file_path": str(ort)}, "agent_type": r}
                e = subprocess.run([hook["command"], *args], input=json.dumps(d), capture_output=True, encoding="utf-8",
                                   env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.ziel), "PYTHONUTF8": "1"})
                if (e.returncode == 0) != (r in duerfen):
                    gut = False
                    print(f"  FEHLER: {r} bei {name}")
            print(f"  {name}: " + ("nur " + ", ".join(duerfen) if duerfen else "für alle Agenten gesperrt"))
        if not gut:
            raise Stopp("Die Sperren arbeiten nicht wie vorgesehen. Bitte nicht starten.")

    def shell_sperren(self):
        """Versucht, die Sperren über die Shell und über eigenen Python-Code zu umgehen."""
        n, cfg = self.ziel.name, lies(self.team)
        hook = lies(self.ziel / ".claude/settings.local.json")["hooks"]["PreToolUse"][-1]["hooks"][0]
        args = [x.replace("${CLAUDE_PROJECT_DIR}", str(self.ziel)) for x in hook["args"]]
        versuche = [f"cat ../{n[:1]}*/holdout.jsonl", f'cat "../{n}-geheim/holdout.jsonl"', "cd .. && grep -r frage .", "python -c 'print(1)'",
                    "curl https://example.invalid"] + [f'ls "{Path(cfg["rohdaten"][q]).as_posix()}"' for q in cfg["rohdaten"] if q not in cfg["freigabe"]]
        for r in ("pruefer", "analyst", "entdecker", "bauer", "fragensteller", "gegenpruefer", "antworter", "einrichter", "aufbereiter"):
            for v in versuche:
                d = {"cwd": str(self.ziel), "tool_name": "Bash", "tool_input": {"command": v}, "agent_type": r}
                e = subprocess.run([hook["command"], *args], input=json.dumps(d), capture_output=True, encoding="utf-8",
                                   env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.ziel), "PYTHONUTF8": "1"})
                if e.returncode != 2:
                    raise Stopp(f"Die Shell-Sperre hält nicht: {r}, {v}. Bitte nicht starten.")
        umg = {**os.environ, "PYTHONUTF8": "1", "NETZ_SPERRE": str(self.ziel), "PYTHONPATH": str(self.ziel / ".claude/sperre")}
        for o in (self.geheim / "holdout.jsonl", self.pruef / "fragen.jsonl"):
            e = subprocess.run([sys.executable, "-c", "import sys; open(sys.argv[1]).read()", str(o)], capture_output=True, encoding="utf-8", env=umg)
            if "Lesesperre" not in e.stderr:
                raise Stopp("Die Lesesperre für Python-Code hält nicht. Bitte nicht starten.")
        print("  Umgehung über Shell und eigenen Code: geprüft, gesperrt")

    def abschluss(self):
        print("Wer darf was lesen? Gerade ausprobiert:")
        self.zugriff()
        self.shell_sperren()
        shutil.rmtree(self.ziel / ".netz/waechter", ignore_errors=True)     # Spuren dieser Probe, gezählt wird nur echtes Claude Code
        self.lauf("git", "add", "-A")
        r = self.lauf("git", "commit", "-qm", "Einrichtung abgeschlossen")
        if r.returncode and self.lauf("git", "status", "--porcelain").stdout.strip():
            raise Stopp("Git konnte nicht speichern. Meist fehlt der Name: git config --global user.name \"Dein Name\" und "
                        "git config --global user.email \"du@firma\"\n" + r.stderr.strip()[-300:])
        print("\nEine Probefrage mit dem echten Claude. Dabei prüfe ich auch, ob Claude Code die Sperren wirklich lädt. Das dauert ein bis zwei Minuten ...")
        ok, t = self.stand("pruefen")
        if not ok:
            raise Stopp("Die Probefrage klappt noch nicht.\n" + t[-800:])
        print(t)
        print(f"""
=== Alles bereit ===

Was der Start tut: Fünf Agenten öffnen sich in VS Code. Der Architekt misst zuerst den Ausgangswert und führt
eine Runde durch. Danach wartet er auf dich. Dauerbetrieb startest du bei ihm mit /loop /runde
Fragt ein Terminal beim ersten Mal, ob du dem Ordner vertraust, bestätige das: Erst dann gelten die Sperren.

Zum Starten in VS Code: Strg+Umschalt+B (Mac: Cmd+Umschalt+B)
Projektordner: {self.ziel}""")
        code = shutil.which("code")
        if code and not os.environ.get("WERKSTATT_CLAUDE") and ja("\nVS Code jetzt öffnen?", True):
            subprocess.run([code, str(self.ziel)])


def voraussetzungen():
    fehlt = []
    if sys.version_info < (3, 10):
        fehlt.append("Python ab 3.10")
    if not shutil.which("git"):
        fehlt.append("Git: https://git-scm.com")
    try:                                        # die Agenten rufen "python" auf, der Platzhalter von Windows zählt nicht
        da = subprocess.run([shutil.which("python") or "python", "-c", "print(6*7)"], capture_output=True, encoding="utf-8", errors="replace").stdout.strip() == "42"
    except OSError:
        da = False
    if not da:
        fehlt.append("Der Befehl python: Die Agenten benutzen ihn. Siehe HILFE.md, erste Zeile")
    c = claude()
    if not c:
        fehlt.append("Claude Code als Kommandozeile: https://code.claude.com/docs/en/setup (das VS-Code-Plugin allein reicht nicht)")
    else:
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", subprocess.run([*c, "--version"], capture_output=True, encoding="utf-8", errors="replace").stdout or "")
        if m and tuple(map(int, m.groups())) < MINDEST:
            fehlt.append(f"Claude Code ab {'.'.join(map(str, MINDEST))}, du hast {m[0]}. Aktualisieren mit: claude update")
        t = subprocess.run([*c, "auth", "status"], capture_output=True, encoding="utf-8", errors="replace").stdout or ""
        if '"loggedIn": false' in t and '"apiProvider": "firstParty"' in t:      # andere Zugänge der Firma prüft erst die Probefrage
            fehlt.append("Anmeldung bei Claude Code: claude starten, mit dem Konto deines Arbeitgebers anmelden, /exit eingeben")
    if fehlt:
        raise Stopp("Es fehlt noch:\n- " + "\n- ".join(fehlt))
    print("Python, Git und Claude Code sind da.")


def main():
    for s in (sys.stdin, sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(line_buffering=True)
    def ort(x):
        y = Path(x.strip("\"'")).expanduser().resolve()
        if not y.exists():
            raise argparse.ArgumentTypeError(f"nicht gefunden: {x}")
        return y
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("projekt", nargs="?")
    p.add_argument("--daten", type=ort, help="Ordner mit den Rohdaten, am besten je Quelle ein Unterordner")
    p.add_argument("--fragen", type=ort, help="Datei oder Ordner mit Testfragen und Musterantworten")
    p.add_argument("--altes-repo", type=ort)
    a, e = p.parse_args(), None
    if a.daten and not a.daten.is_dir():
        p.error("--daten muss ein Ordner sein")
    try:
        print("Willkommen. Ich führe dich in sechs Schritten bis zum Start. Abbrechen geht jederzeit mit Strg+C.")
        titel(1, "Voraussetzungen")
        voraussetzungen()
        titel(2, "Projekt")
        ziel = Path(a.projekt or (str(HIER.parent / "Wissensnetz") if a.daten else None) or
                    frage("Wo soll das neue Projekt liegen?", str(HIER.parent / "Wissensnetz")).strip("\"'")).expanduser().resolve()
        e = Einrichtung(ziel, a.daten, a.fragen, a.altes_repo)
        if re.search(r"onedrive|dropbox|google drive|icloud", str(ziel), re.I) and not ja(
                "Dieser Ordner wird vermutlich in eine Cloud hochgeladen, samt Netz und Fragen. Trotzdem hier anlegen?", False):
            raise Stopp("Bitte einen Ordner ohne Cloud-Abgleich wählen, unter Windows etwa: python start.py C:\\netz")
        if (ziel / "netz/netz.py").exists():
            print("Projekt gefunden, ich mache dort weiter.")
        else:
            e.anlegen(not a.daten and ja("Zuerst mit künstlichen Daten ausprobieren? Empfohlen beim ersten Mal", True))
        titel(3, "Daten")
        e.daten()
        titel(4, "Fragen")
        e.fragen()
        titel(5, "Anschließen")
        e.anschliessen()
        titel(6, "Prüfen und starten")
        e.abschluss()
    except (Stopp, KeyboardInterrupt) as x:
        print(f"\n{x or 'Abgebrochen.'}")
        if e and (e.ziel / "netz/netz.py").exists():
            rest = "".join(f' --{n} "{w}"' for n, w in (("daten", a.daten), ("fragen", a.fragen), ("altes-repo", a.altes_repo)) if w and "anderen Daten" not in str(x))
            print(f'\nWeitermachen: python "{HIER / "start.py"}" "{e.ziel}"{rest}\nHakt es: HILFE.md')
        sys.exit(1)


if __name__ == "__main__":
    main()
