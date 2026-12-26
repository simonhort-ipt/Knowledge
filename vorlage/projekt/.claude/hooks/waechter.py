#!/usr/bin/env python3
"""Wächter: prüft vor jedem Werkzeugaufruf, ob die Rolle das darf. Exit 2 blockiert.

Für die Rollen gilt eine Erlaubnisliste: Was hier nicht steht, ist gesperrt. Das gilt für Dateien und Shell-Befehle.
Was erlaubt ist, wird ohne Rückfrage ausgeführt, damit die Runden unbeaufsichtigt laufen.
Python-Code, den der Bauer schreibt, prüft zusätzlich .claude/sperre/sitecustomize.py beim Ausführen.
"""
import glob, json, os, re, shlex, sys, tempfile
from pathlib import Path

SCHREIBEN = {"Edit", "Write", "NotebookEdit", "MultiEdit"}
ERLAUBT = {  # Wer darf wohin schreiben (relativ zum Projekt; {p} = Prüfstand)
    "architekt": ["wissen/STATUS.md", "wissen/LEHREN.md", "wissen/auftraege/"],
    "pruefer": ["wissen/pruefbericht.md", "{p}/rohbestand.py"],
    "fragensteller": ["{p}/neu.jsonl"],
    "gegenpruefer": [],
    "antworter": [],
    "analyst": ["wissen/luecken.md"],
    "entdecker": ["netz/themen.json", "wissen/entdeckungen.md"],
    "einrichter": ["netz/adapter/", "team.json", "{p}/rohbestand.py", "{p}/altes_system.py"],
    "aufbereiter": ["{p}/alle.jsonl"],
}
BAUER_TABU = ["netz/themen.json", "netz/gelernt.json", "wissen/", ".claude/", ".vscode/", ".git/", "team.json"]
SHELL_VERBOTEN = [r"\bgit\s+push\b", r"\bgit\s+reset\s+--hard\b", r"\bgit\s+clean\b", r"\bgit\s+checkout\s+--\s"]
# Shell: Unterbefehle von netz.py je Rolle, dazu Git, Tests und einfache Lesebefehle
FRAGEN_AN_NETZ = {"suche", "zaehle", "oeffne", "verbinde", "themen", "thema", "verwandt", "vorgang", "felder", "rechne", "abgleich", "sql", "register"}
NETZ = {
    "antworter": FRAGEN_AN_NETZ,
    "pruefer": {"zustand", "ids", "stichprobe"},
    "analyst": FRAGEN_AN_NETZ | {"zustand", "ids", "stichprobe", "entdecke"},
    "entdecker": FRAGEN_AN_NETZ | {"zustand", "stichprobe", "entdecke", "sichte", "baue"},
    "bauer": FRAGEN_AN_NETZ | {"zustand", "ids", "stichprobe", "entdecke", "baue"},
    "fragensteller": {"ids"},
    "einrichter": FRAGEN_AN_NETZ | {"zustand", "ids", "stichprobe", "baue"},
    "aufbereiter": FRAGEN_AN_NETZ | {"ids"},
}
GIT_LESEN = {"status", "diff", "log", "show"}
GIT = {"bauer": GIT_LESEN | {"add", "commit", "revert"}, "entdecker": GIT_LESEN | {"add", "commit", "revert"}, "analyst": GIT_LESEN, "pruefer": GIT_LESEN}
LESEN = {"cat", "head", "tail", "grep", "rg", "ls", "wc", "cut"}
STAND = {"runde", "annehmen", "bestand", "vergleich", "status", "pruefen"}


def nein(grund):
    print("Wächter: " + grund, file=sys.stderr)
    sys.exit(2)


def in_(p, basis):
    p, basis = os.path.normcase(str(p)), os.path.normcase(str(basis))
    return p == basis or p.startswith(basis.rstrip("\\/") + os.sep)


def frei():
    """Erlaubt und ohne Rückfrage. Verbotsregeln aus den Einstellungen gelten weiter."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                             "permissionDecisionReason": "Wächter: für diese Rolle vorgesehen"}}))
    sys.exit(0)


def zerteile(bef, tool):
    """Zerlegt in Befehle einer Pipe. Alles, womit sich etwas verstecken lässt, wird abgelehnt."""
    if re.search(r"[`$\r\n\0]|\\[\"']", bef) or (tool == "PowerShell" and re.search("[„“”‘’‚‛]", bef)):
        nein("Bitte ein einfacher, einzeiliger Befehl ohne ` $ und maskierte oder typografische Anführungszeichen.")
    aussen = re.sub(r"\"[^\"]*\"|'[^']*'", lambda m: "x" * len(m[0]), bef)
    if re.search(r"[;&<>(){}\"']", aussen):
        nein("Bitte nur ein Befehl pro Aufruf, ohne Verkettung, Umleitung oder Klammern außerhalb von Anführungszeichen.")
    teile, start = [], 0
    for m in [*re.finditer(r"\|", aussen), None]:
        stueck = bef[start:m.start() if m else None].strip()
        if tool == "PowerShell":
            w = [x.strip("\"'") for x in re.findall(r"(?:\"[^\"]*\"|'[^']*'|\S)+", stueck)]
        else:
            w = shlex.split(stueck)
        if not w:
            nein("Leerer Befehl.")
        teile.append(w)
        start = m.end() if m else 0
    return teile


def pruefe_shell(rolle, tool, bef, cwd, projekt, pruef, darf_lesen):
    if cwd.resolve() != projekt:
        nein("Bitte aus dem Projektordner arbeiten.")
    teile = zerteile(bef, tool)
    for nr, w in enumerate(teile):
        prog, rest = w[0].casefold(), w[1:]
        if prog in LESEN and tool != "PowerShell" and rolle != "antworter":
            if any(re.match(r"--(pre|filter|pager|view|save|hostname)", x) for x in rest):
                nein("Diese Option ist gesperrt.")
            orte = []
            for x in rest:                          # auch --datei=../x und -f../x
                m = re.search(r"(\.\.([\\/]|$)|~|[\\/]).*", x) if x.startswith("-") else None
                orte.append(m[0] if m else "" if x.startswith("-") else x)
            if prog in ("grep", "rg") and not any(re.match(r"-[a-zA-Z]*[ef]|--(regexp|file)", x) for x in rest):
                muster = next((n for n, x in enumerate(rest) if not x.startswith("-")), None)
                if muster is not None:              # das Suchwort selbst ist kein Ort
                    orte[muster] = ""
            for x in filter(None, orte):
                if not re.search(r"[\\/~*?\[]|\.\.", x) and not (cwd / x).exists():
                    continue
                voll = os.path.join(str(cwd), os.path.expanduser(x))
                for t in {voll, *glob.glob(voll)}:
                    darf_lesen(Path(t).resolve(), True)
            if prog in ("ls", "grep", "rg") and nr == 0 and not any(orte):
                darf_lesen(cwd.resolve(), True)
            continue
        if len(teile) > 1:
            nein("In einer Pipe sind nur einfache Lesebefehle erlaubt: " + ", ".join(sorted(LESEN)))
        if re.fullmatch(r"python3?(\.exe)?|py(\.exe)?", prog) and rest:
            skript, args = rest[0].replace("\\", "/"), rest[1:]
            if skript == "netz/netz.py" and args and args[0] in NETZ.get(rolle, ()):
                return
            if rolle in ("bauer", "analyst", "einrichter") and skript == "netz/confluence.py":
                for x in args:
                    darf_lesen((cwd / os.path.expanduser(x)).resolve(), True)
                return
            if rolle == "einrichter" and re.fullmatch(r"netz/adapter/\w+\.py", skript):
                return
            if rolle == "aufbereiter" and skript == f"../{pruef.name}/pruefstand.py" and args[:1] == ["teilen"] and args[-1] == "--nur-pruefen":
                return
            if rolle == "bauer" and (re.fullmatch(r"(netz|tests)/[\w/-]+\.py", skript) or (skript == "-m" and args[:1] == ["unittest"])):
                return
            if rolle == "pruefer" and skript == f"../{pruef.name}/pruefstand.py" and args and args[0] in STAND:
                return
            if rolle in ("pruefer", "einrichter") and skript == f"../{pruef.name}/rohbestand.py":
                return
        if prog == "git" and rest and rest[0] in GIT.get(rolle, ()):
            pfade, x = [], iter(rest[1:])
            for y in x:
                if y in ("-m", "--message", "-am"):
                    next(x, None)
                elif not y.startswith(("-m", "--message=")):
                    pfade.append(y)
            if any(re.search(r"(^|[=:])(\.\.([\\/]|$)|[\\/~]|[A-Za-z]:[\\/])|[\\/]\.\.([\\/]|$)", y) or re.match(r"--(no-index|output|ext|textconv|file|template)|-F|-t", y) for y in pfade):
                nein("Git bitte nur mit Dateien im Projekt.")
            return
        nein(f"Dieser Befehl ist für {rolle} nicht vorgesehen. Möglich sind: python netz/netz.py "
             + "|".join(sorted(NETZ.get(rolle, ()))) + (", python netz/*.py, python -m unittest, git" if rolle == "bauer" else "")
             + ("" if tool == "PowerShell" else ", einfache Lesebefehle (" + ", ".join(sorted(LESEN)) + ")") + ". Dateien liest du sonst mit Read, Grep und Glob.")


def main():
    d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    projekt = Path(os.environ.get("CLAUDE_PROJECT_DIR") or d["cwd"]).resolve()
    pruef = projekt.parent / (projekt.name + "-pruefstand")
    geheim = projekt.parent / (projekt.name + "-geheim")
    rolle, tool, ein = d.get("agent_type") or "", d.get("tool_name", ""), d.get("tool_input") or {}
    cwd = Path(d.get("cwd") or projekt)
    if rolle not in (*ERLAUBT, "bauer"):
        rolle = ""
    if rolle:                                       # Lebenszeichen: Prüfstand und Assistent sehen daran, dass Claude Code den Wächter lädt
        try:
            z = projekt / ".netz" / "waechter"
            z.mkdir(parents=True, exist_ok=True)
            (z / rolle).write_text("", encoding="utf-8")
        except OSError:
            pass
    if rolle and (tool.startswith("mcp__") or tool in ("WebFetch", "WebSearch")):
        nein("Die Werkstatt arbeitet nur mit den lokalen, freigegebenen Daten. Internet und Konnektoren sind gesperrt.")
    if rolle and tool in ("Agent", "Task", "Workflow"):
        nein("Helfer hätten nicht die Sperren dieser Rolle. Bitte selbst erledigen.")
    snaps, gesperrt, altes, fragenorte = [], [], [], [pruef / "eingang"]
    if (projekt / "team.json").exists():
        cfg = json.loads((projekt / "team.json").read_text(encoding="utf-8-sig"))
        roh = {q: (projekt / p).resolve() for q, p in cfg.get("rohdaten", {}).items()}
        snaps = [p for q, p in roh.items() if q in cfg.get("freigabe", [])]
        gesperrt = [p for q, p in roh.items() if q not in cfg.get("freigabe", [])]
        fragenorte += [Path(o).resolve() for o in cfg.get("gesperrte_orte", [])]
        altes = [(projekt / cfg["altes_repo"]).resolve()] if cfg.get("altes_repo") else []
    nur_lesen = snaps + gesperrt + altes
    # Alle Testfragen am Stück: für Agenten immer tabu, für die Einrichtung nur bis zur Aufteilung
    if rolle in ("", "aufbereiter") and not (pruef / "fragen.jsonl").exists():
        fragenorte = [] if not rolle else fragenorte[1:]
    sitzungen = Path.home() / ".claude" / "projects"
    # Claude Code lagert lange Ausgaben in einen eigenen Ordner im Temp-Verzeichnis aus
    zwischen = [p.resolve() for t in {tempfile.gettempdir(), "/tmp"} for p in Path(t).glob("claude*")]
    lesbar = {"gegenpruefer": snaps, "antworter": []}.get(rolle, [projekt, *snaps, *zwischen]
              + (altes if rolle in ("bauer", "analyst", "einrichter") else [])
              + ([pruef / "rohbestand.py", pruef / "altes_system.py"] if rolle == "einrichter" else [])
              + ([pruef] if rolle in ("pruefer", "analyst", "fragensteller", "aufbereiter") else []))

    def darf_lesen(ziel, suche=False):
        if in_(ziel, geheim):
            nein("Der geheime Ordner ist für alle Sessions gesperrt.")
        if any(in_(ziel, o) for o in fragenorte) or (rolle not in ("", "aufbereiter") and ziel == pruef / "alle.jsonl"):
            nein("Die vollständigen Testfragen sind gesperrt.")
        if any(in_(ziel, g) for g in gesperrt):
            nein("Diese Quelle ist nicht freigegeben (team.json, freigabe).")
        if rolle and rolle != "fragensteller" and ziel == pruef / "neu.jsonl":
            nein("Neue Fragen sind bis zur Aufteilung gesperrt.")
        if suche and any(in_(o, ziel) for o in (*fragenorte, *gesperrt, geheim)):
            nein("Diese Suche würde gesperrte Orte erfassen. Bitte enger suchen.")
        if suche and rolle and rolle != "aufbereiter" and ziel == pruef and ((pruef / "alle.jsonl").exists() or (pruef / "neu.jsonl").exists()):
            nein("Bitte die Datei im Prüfstand genau angeben.")
        if not rolle:
            return
        if in_(ziel, sitzungen):                    # nur ausgelagerte Werkzeugausgaben, keine Gesprächsverläufe
            if suche or ziel.suffix == ".jsonl":
                nein("Gesprächsverläufe anderer Sessions sind gesperrt.")
            if rolle not in ("gegenpruefer", "antworter"):
                return
        if not any(in_(ziel, o) for o in lesbar):
            nein(f"{rolle} darf hier nicht lesen. Erlaubt: " + (", ".join(map(str, lesbar)) or "nur netz.py"))

    if tool in ("Bash", "PowerShell", "Monitor"):
        bef = str(ein.get("command", ""))
        if rolle:
            pruefe_shell(rolle, tool, bef.strip(), cwd, projekt, pruef, darf_lesen)
            if tool == "Monitor" or ein.get("dangerouslyDisableSandbox"):
                return
            frei()
        klein = bef.casefold().replace("\\", "/")     # Einrichtung und Nutzer: nur grobe Prüfung des Befehlstexts
        if geheim.name.casefold() in klein:
            nein("Der geheime Ordner ist für alle Sessions gesperrt.")
        for o in fragenorte:
            if o.as_posix().casefold() in klein or f"{o.parent.name}/{o.name}".casefold() in klein:
                nein("Die vollständigen Testfragen sind gesperrt.")
        for g in gesperrt:
            if g.as_posix().casefold() in klein:
                nein("Diese Quelle ist nicht freigegeben (team.json, freigabe).")
        for m in SHELL_VERBOTEN:
            if re.search(m, bef):
                nein("Dieser Git-Befehl ist gesperrt. Zum Zurücknehmen git revert nutzen.")
        return
    if tool not in (*SCHREIBEN, "Read", "Grep", "Glob"):
        return

    ziel = Path(os.path.expanduser(str(ein.get("file_path") or ein.get("notebook_path") or ein.get("path") or cwd)))
    ziel = (ziel if ziel.is_absolute() else cwd / ziel).resolve()
    if rolle == "antworter":
        nein("Der antwortende Agent arbeitet nur mit netz.py.")
    darf_lesen(ziel, tool in ("Grep", "Glob"))
    if tool in ("Grep", "Glob"):
        muster = str(ein.get("pattern", "")) if tool == "Glob" else str(ein.get("glob", ""))
        if ".." in muster or (tool == "Glob" and re.match(r"[\\/~]|[A-Za-z]:", muster)):
            nein("Suchmuster darf den Ordner nicht verlassen. Den Ordner bitte als path angeben.")
    if tool in SCHREIBEN:
        if any(in_(ziel, s) for s in nur_lesen):
            nein("Rohdaten und altes Repo sind nur lesbar.")
        if rolle in ERLAUBT:
            orte = [Path(o.replace("{p}", str(pruef))) for o in ERLAUBT[rolle]]
            if not any(in_(ziel, o if o.is_absolute() else projekt / o) for o in orte):
                nein(f"{rolle} darf nur hier schreiben: " + ", ".join(ERLAUBT[rolle]).replace("{p}", pruef.name))
        elif rolle == "bauer":
            if not in_(ziel, projekt):
                nein("bauer schreibt nur im Projektordner.")
            if any(in_(ziel, projekt / o) for o in BAUER_TABU) and not in_(ziel, projekt / "wissen/berichte"):
                nein("bauer ändert keine Team- und Wissensdateien, nur wissen/berichte/.")
            if ziel.name.casefold() in ("sitecustomize.py", "usercustomize.py"):
                nein("Diese Datei würde die Lesesperre ersetzen.")
    if rolle:
        frei()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # im Zweifel sperren
        nein(f"Interner Fehler, Aufruf gesperrt: {type(e).__name__}: {e}")
