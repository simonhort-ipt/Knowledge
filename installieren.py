#!/usr/bin/env python3
"""Legt die Werkstatt als neues, eigenes Projekt an. Altes Repo und Rohdaten bleiben unberührt.

  python installieren.py NEUER_ORDNER --altes-repo PFAD    neues Projekt neben deinem bisherigen
  python installieren.py NEUER_ORDNER --demo               mit künstlichen Daten, sofort startklar
  python installieren.py ORDNER --aktualisieren            neue Version einspielen, geänderte Dateien als .alt sichern
"""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

VORLAGE = Path(__file__).resolve().parent / "vorlage"
SCHUTZ = (".claude/", "pruefstand.py")                 # Regeln und Messung gelten immer in der neuen Fassung
NUTZERDATEN = ("team.json", "synonyme.json", "themen.json")
ROLLEN = ["pruefer", "analyst", "entdecker", "bauer", "architekt"]


def lade(p):
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}


def speichere(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def regelpfad(p):
    """Absoluter Pfad in der Schreibweise der Berechtigungsregeln: //home/x oder //c/x."""
    x = p.as_posix()
    return f"//{x[0].lower()}{x[2:]}" if x[1:2] == ":" else "/" + x


def vorlagen(ziel):
    """Jede Datei der Vorlage: (Name, Vorlage, Ort im Projekt, zuletzt eingespielte Fassung)."""
    pruef = ziel.parent / f"{ziel.name}-pruefstand"
    for art, nach in (("projekt", ziel), ("pruefstand", pruef)):
        for q in sorted((VORLAGE / art).rglob("*")):
            if q.is_file() and "__pycache__" not in q.parts:
                rel = q.relative_to(VORLAGE / art)
                yield rel.as_posix(), q, nach / rel, pruef / ".vorlage" / art / rel


def inhalt(p):
    return p.read_bytes().replace(b"\r\n", b"\n") if p.exists() else None


def veraltet(ziel):
    return any(inhalt(b) != inhalt(q) for _, q, _, b in vorlagen(ziel))


def fuehre_zusammen(z, b, q):
    """Neue Fassung und Änderungen des Bauers. None, wenn beides nicht zusammenpasst."""
    r = subprocess.run(["git", "merge-file", "-p", str(z), str(b), str(q)], capture_output=True)
    if r.returncode:
        return None
    try:
        if z.suffix == ".py":
            compile(r.stdout, str(z), "exec")
    except (SyntaxError, ValueError):
        return None
    return r.stdout


def demo_anlegen(ziel, pruef, cfg):
    sys.path.insert(0, str(VORLAGE / "demo"))
    sys.dont_write_bytecode = True
    import welt
    roh = ziel.parent / f"{ziel.name}-rohdaten"
    welt.schreibe(roh)
    for q in (VORLAGE / "demo/adapter").glob("*.py"):
        shutil.copyfile(q, ziel / "netz/adapter" / q.name)
    shutil.copyfile(VORLAGE / "demo/rohbestand.py", pruef / "rohbestand.py")
    (pruef / "alle.jsonl").write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in welt.fragen()), encoding="utf-8")
    quellen = ["jira", "wiki", "chat", "git", "treffen"]
    cfg.update(rohdaten={q: str(roh / q) for q in quellen}, freigabe=quellen,
               rohbestand_befehl=["python", f"../{pruef.name}/rohbestand.py"], paket_groesse=20, nicht_sichten=["git"])


def main():
    if sys.version_info < (3, 9):
        sys.exit("Bitte Python 3.9 oder neuer verwenden.")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ordner")
    p.add_argument("--altes-repo")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--aktualisieren", action="store_true")
    a = p.parse_args()
    if not shutil.which("git"):
        sys.exit("Git wurde nicht gefunden.")
    ziel, neu_version = Path(a.ordner).expanduser().resolve(), a.aktualisieren
    alt_repo = Path(a.altes_repo).expanduser().resolve() if a.altes_repo else None
    if alt_repo and not alt_repo.is_dir():
        sys.exit(f"Altes Repo nicht gefunden: {alt_repo}")
    if alt_repo and (ziel == alt_repo or alt_repo in ziel.parents or ziel in alt_repo.parents):
        sys.exit("Der neue Ordner muss außerhalb des alten Repos liegen.")
    if VORLAGE.parent in (ziel, *ziel.parents):
        sys.exit("Bitte einen Ordner außerhalb dieses Pakets wählen, damit keine Arbeitsdaten im Paket-Repo landen.")
    if neu_version:
        if not (ziel / "netz/netz.py").exists():
            sys.exit("Hier liegt keine Werkstatt.")
    elif any(x.exists() and (not x.is_dir() or any(x.iterdir()))
             for x in (ziel, *(ziel.parent / f"{ziel.name}-{n}" for n in ("pruefstand", "geheim", "rohdaten")))):
        sys.exit(f"{ziel.name} oder ein zugehöriger Ordner ist nicht leer. Bitte einen neuen Namen wählen.")
    ziel.mkdir(parents=True, exist_ok=True)
    pruef, geheim = (ziel.parent / f"{ziel.name}-{x}" for x in ("pruefstand", "geheim"))
    lokal, tasks = ziel / ".claude/settings.local.json", ziel / ".vscode/tasks.json"
    try:                                          # erst alles lesen, dann erst schreiben
        s, t, team = lade(lokal), lade(tasks), lade(ziel / "team.json")
    except ValueError as e:
        sys.exit(f"Abbruch, nichts geändert: settings.local.json, tasks.json oder team.json ist kein reines JSON ({e}).\n"
                 "Kommentare entfernen und erneut starten.")

    behalten, offen = [], []
    for name, q, z, b in vorlagen(ziel):
        neu, war, basis = inhalt(q), inhalt(z), inhalt(b)
        if war is None or not neu_version and war == neu:
            z.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(q, z)
        elif war == neu:
            pass
        elif q.name in NUTZERDATEN or not neu_version:
            if q.name != "team.json":
                behalten.append(str(z))
        elif war == basis:
            shutil.copyfile(q, z)
        elif neu == basis and not name.startswith(SCHUTZ):
            pass                                          # nur der Bauer hat geändert, das bleibt
        else:
            beides = fuehre_zusammen(z, b, q) if basis is not None and not name.startswith(SCHUTZ) else None
            shutil.copyfile(z, z.with_name(z.name + ".alt"))
            if beides is None:
                shutil.copyfile(q, z)
                if not name.startswith(SCHUTZ):
                    offen.append(name)
            else:
                z.write_bytes(beides)
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(q, b)
    for o in (geheim, ziel / "wissen/auftraege", ziel / "wissen/berichte", ziel / "netz/adapter"):
        o.mkdir(parents=True, exist_ok=True)

    if not neu_version:
        cfg = lade(ziel / "team.json")
        cfg["altes_repo"] = str(alt_repo) if alt_repo else ""
        if a.demo:
            demo_anlegen(ziel, pruef, cfg)
        speichere(ziel / "team.json", cfg)
    vorgabe = lade(VORLAGE / "projekt/team.json")          # nur fehlende Einträge ergänzen
    if team and set(vorgabe) - set(team):
        speichere(ziel / "team.json", {**vorgabe, **team})

    hook = {"type": "command", "command": sys.executable, "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/waechter.py"],
            "timeout": 15, "onFailure": "block"}
    pre = s.setdefault("hooks", {}).setdefault("PreToolUse", [])
    pre[:] = [e for e in pre if "waechter.py" not in json.dumps(e)]
    pre.append({"matcher": "Bash|PowerShell|Monitor|Read|Grep|Glob|Edit|Write|NotebookEdit|WebFetch|WebSearch|Agent|Task|Workflow|mcp__.*", "hooks": [hook]})
    p = s.setdefault("permissions", {})
    for art, regeln in {
        "allow": [f"Bash(python ../{pruef.name}/pruefstand.py *)", f"Bash(python3 ../{pruef.name}/pruefstand.py *)",
                  f"PowerShell(python ../{pruef.name}/pruefstand.py *)",
                  "Bash(python netz/netz.py *)", "Bash(python3 netz/netz.py *)", "PowerShell(python netz/netz.py *)",
                  "Bash(python netz/confluence.py *)", "Bash(python3 netz/confluence.py *)", "PowerShell(python netz/confluence.py *)",
                  "Bash(python -m unittest *)", "Bash(git add *)", "Bash(git commit *)", "Bash(git revert *)"],
        "deny": [f"Read({regelpfad(geheim)}/**)", "Bash(git push *)", "PowerShell(git push *)"],
    }.items():
        liste = p.setdefault(art, [])
        liste += [r for r in regeln if r not in liste]
    speichere(lokal, s)

    t.setdefault("version", "2.0.0")
    namen = [f"Agent: {r}" for r in ROLLEN]
    alt = [x for x in t.get("tasks", []) if x.get("label") not in (*namen, "Start", "Neue Fragen erzeugen")]
    neu = []
    for r, n in zip(ROLLEN, namen):
        args = ["--agent", r, "--name", r, "--strict-mcp-config"] + (["/runde"] if r == "architekt" else [])
        if r in ("pruefer", "analyst"):
            args += ["--add-dir", f"../{pruef.name}"]
        umgebung = {"PATH": f"{Path(sys.executable).parent}{os.pathsep}${{env:PATH}}",     # damit jede Session python findet
                    **({"NETZ_SPERRE": str(ziel), "PYTHONPATH": str(ziel / ".claude/sperre")} if r == "bauer" else {})}
        neu.append({"label": n, "options": {"env": umgebung}, "type": "shell", "command": shutil.which("claude") or "claude", "args": args, "isBackground": True,
                    "problemMatcher": [], "presentation": {"panel": "dedicated", "reveal": "always", "focus": r == "architekt"}})
    t["tasks"] = alt + neu + [{"label": "Start", "dependsOn": namen, "dependsOrder": "parallel", "problemMatcher": [], "group": {"kind": "build", "isDefault": True}},
        {"label": "Neue Fragen erzeugen", "type": "process", "command": sys.executable,
         "args": [f"../{pruef.name}/pruefstand.py", "neue-fragen"], "options": {"cwd": "${workspaceFolder}"},
         "problemMatcher": [], "presentation": {"panel": "dedicated", "reveal": "always", "focus": True}}]
    speichere(tasks, t)

    gi = ziel / ".gitignore"
    alt_gi = gi.read_text(encoding="utf-8") if gi.exists() else ""
    fehlt = [z for z in (".claude/settings.local.json", "*.alt", "wissen/", ".netz/", "__pycache__/") if z not in alt_gi.splitlines()]
    if fehlt:
        gi.write_text(alt_gi + ("\n" if alt_gi and not alt_gi.endswith("\n") else "") + "\n".join(fehlt) + "\n", encoding="utf-8")

    if not (ziel / ".git").exists():
        subprocess.run(["git", "-C", str(ziel), "init", "-q"], check=True)
        for k, v in (("core.longpaths", "true"), ("core.autocrlf", "false")):      # Windows: lange Pfade, keine umgeschriebenen Zeilenenden
            subprocess.run(["git", "-C", str(ziel), "config", k, v], check=True)
    if not subprocess.run(["git", "-C", str(ziel), "config", "user.email"], capture_output=True).stdout.strip():
        for k, v in (("user.name", "Werkstatt"), ("user.email", "werkstatt@localhost")):      # nur für dieses Projekt
            subprocess.run(["git", "-C", str(ziel), "config", k, v], check=True)
    if a.demo and not neu_version:
        def lauf(*b, **k):
            return subprocess.run(b, cwd=ziel, capture_output=True, encoding="utf-8", errors="replace", **k)
        for b in ([sys.executable, "netz/netz.py", "baue"],
                  [sys.executable, str(pruef / "pruefstand.py"), "teilen", str(pruef / "alle.jsonl")]):
            e = lauf(*b)
            if e.returncode:
                sys.exit("Demo konnte nicht vorbereitet werden: " + e.stderr)
        lauf("git", "add", "-A")
        fertig = lauf("git", "commit", "-qm", "Werkstatt angelegt").returncode == 0
        if not fertig:
            print("Bitte einmal selbst committen: git add -A, dann git commit -m start (Git-Name fehlt vermutlich).")

    for d in offen:
        print(f"Offen: {d}")
    print(f"Fertig.\n  Projekt:    {ziel}\n  Prüfstand:  {pruef}\n  Geheim:     {geheim}")
    if behalten:
        print("Schon vorhanden und unverändert gelassen (neue Version einspielen mit --aktualisieren):\n  " + "\n  ".join(behalten))
    if neu_version:
        print("\nWeiter: committen und die Sessions neu starten.")
    elif a.demo:
        print("\nWeiter: in VS Code öffnen, im Terminal einmal 'claude' starten und dem Ordner vertrauen. Dann Task 'Start'.")
    else:
        print("\nWeiter: in VS Code öffnen, im Terminal 'claude' starten, /einrichten eingeben.")


if __name__ == "__main__":
    for s_ in (sys.stdout, sys.stderr):
        s_.reconfigure(encoding="utf-8")
    main()
