#!/usr/bin/env python3
"""Wächter: prüft vor jedem Werkzeugaufruf, ob die Rolle das darf. Exit 2 blockiert.

Schützt Dateiwerkzeuge zuverlässig. Bei Shell-Befehlen erkennt er nur, was im Befehlstext steht.
"""
import json, os, re, sys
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
}
BAUER_TABU = ["netz/themen.json", "wissen/", ".claude/", ".vscode/", "team.json"]
SHELL_VERBOTEN = [r"\bgit\s+push\b", r"\bgit\s+reset\s+--hard\b", r"\bgit\s+clean\b", r"\bgit\s+checkout\s+--\s"]


def nein(grund):
    print("Wächter: " + grund, file=sys.stderr)
    sys.exit(2)


def in_(p, basis):
    p, basis = os.path.normcase(str(p)), os.path.normcase(str(basis))
    return p == basis or p.startswith(basis.rstrip("\\/") + os.sep)


def main():
    d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    projekt = Path(os.environ.get("CLAUDE_PROJECT_DIR") or d["cwd"]).resolve()
    pruef = projekt.parent / (projekt.name + "-pruefstand")
    geheim = projekt.parent / (projekt.name + "-geheim")
    rolle, tool, ein = d.get("agent_type") or "", d.get("tool_name", ""), d.get("tool_input") or {}
    if rolle not in (*ERLAUBT, "bauer"):
        rolle = ""
    snaps, gesperrt, nur_lesen, fragenorte = [], [], [], [pruef / "eingang"]
    if (projekt / "team.json").exists():
        cfg = json.loads((projekt / "team.json").read_text(encoding="utf-8-sig"))
        roh = {q: (projekt / p).resolve() for q, p in cfg.get("rohdaten", {}).items()}
        snaps = [p for q, p in roh.items() if q in cfg.get("freigabe", [])]
        gesperrt = [p for q, p in roh.items() if q not in cfg.get("freigabe", [])]
        fragenorte += [Path(o).resolve() for o in cfg.get("gesperrte_orte", [])]
        nur_lesen = list(roh.values()) + ([(projekt / cfg["altes_repo"]).resolve()] if cfg.get("altes_repo") else [])
    # Alle Testfragen am Stück: für Agenten immer tabu, für die Einrichtung nur bis zur Aufteilung
    if not rolle and not (pruef / "fragen.jsonl").exists():
        fragenorte = []
    kein_pruefstand = rolle in ("bauer", "architekt", "gegenpruefer", "entdecker")
    sitzungen = Path.home() / ".claude" / "projects"

    if tool in ("Bash", "PowerShell", "Monitor"):
        bef = str(ein.get("command", ""))
        klein = bef.casefold()
        if geheim.name.casefold() in klein:
            nein("Der geheime Ordner ist für alle Sessions gesperrt.")
        if kein_pruefstand and pruef.name.casefold() in klein:
            nein("Diese Rolle darf nicht auf den Prüfstand zugreifen.")
        if rolle and re.search(r"\.claude[\\/]+projects", bef):
            nein("Gesprächsverläufe anderer Sessions sind gesperrt.")
        if rolle and rolle != "fragensteller" and "neu.jsonl" in klein:
            nein("Neue Fragen sind bis zur Aufteilung gesperrt.")
        if rolle == "gegenpruefer":
            nein("Der Gegenprüfer arbeitet ohne Shell.")
        if rolle == "antworter" and not re.fullmatch(
                r"python3?(\.exe)? netz[/\\]netz\.py (suche|zaehle|oeffne|verbinde|themen|thema)( [^;&|`$<>\r\n]*)?", bef.strip()):
            nein("Erlaubt ist nur: python netz/netz.py suche|zaehle|oeffne|verbinde|themen|thema ..., ein Befehl ohne Sonderzeichen ; & | ` $ < >")
        for o in fragenorte:
            if str(o).casefold() in klein or o.as_posix().casefold() in klein or f"{o.parent.name}/{o.name}".casefold() in klein.replace("\\", "/"):
                nein("Die vollständigen Testfragen sind gesperrt.")
        for g in gesperrt:
            if str(g).casefold() in klein or g.as_posix().casefold() in klein:
                nein("Diese Quelle ist nicht freigegeben (team.json, freigabe).")
        for m in SHELL_VERBOTEN:
            if re.search(m, bef):
                nein("Dieser Git-Befehl ist gesperrt. Zum Zurücknehmen git revert nutzen.")
        if rolle in ("bauer", "architekt", "analyst", "entdecker") and re.search(r"(\.\.[\\/]?[*?\[]|\.\.\s*$)", bef):
            nein("Bitte keine Suche oberhalb des Projektordners.")
        return

    roh = ein.get("file_path") or ein.get("notebook_path") or ein.get("path") or d.get("cwd") or str(projekt)
    ziel = Path(os.path.expanduser(str(roh)))
    ziel = (ziel if ziel.is_absolute() else Path(d.get("cwd") or projekt) / ziel).resolve()

    if rolle == "antworter":
        nein("Der antwortende Agent arbeitet nur mit netz.py.")
    if any(in_(ziel, o) for o in fragenorte) or (rolle and ziel == pruef / "alle.jsonl"):
        nein("Die vollständigen Testfragen sind gesperrt.")
    if tool in ("Grep", "Glob") and any(in_(o, ziel) for o in (*fragenorte, *gesperrt)):
        nein("Diese Suche würde gesperrte Orte erfassen. Bitte enger suchen.")
    if any(in_(ziel, g) for g in gesperrt):
        nein("Diese Quelle ist nicht freigegeben (team.json, freigabe).")
    if in_(ziel, geheim):
        nein("Der geheime Ordner ist für alle Sessions gesperrt.")
    if kein_pruefstand and in_(ziel, pruef):
        nein("Diese Rolle darf nicht auf den Prüfstand zugreifen.")
    if rolle and in_(ziel, sitzungen) and (ziel.suffix == ".jsonl" or tool != "Read"):
        nein("Gesprächsverläufe anderer Sessions sind gesperrt.")
    if rolle and rolle != "fragensteller" and ziel == pruef / "neu.jsonl":
        nein("Neue Fragen sind bis zur Aufteilung gesperrt.")
    if rolle == "gegenpruefer" and not any(in_(ziel, s) for s in snaps):
        nein("Der Gegenprüfer liest nur in den Rohdaten-Ordnern: " + ", ".join(map(str, snaps)))
    if tool in ("Grep", "Glob"):
        if ziel != projekt and in_(projekt, ziel):
            nein("Suche bitte innerhalb des Projektordners starten.")
        if ".." in str(ein.get("pattern", "")) and tool == "Glob" or ".." in str(ein.get("glob", "")):
            nein("Suchmuster darf den Projektordner nicht verlassen.")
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


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # im Zweifel sperren
        nein(f"Interner Fehler, Aufruf gesperrt: {type(e).__name__}: {e}")
