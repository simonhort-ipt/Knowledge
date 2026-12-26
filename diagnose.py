#!/usr/bin/env python3
"""Fasst den Zustand eines Projekts so zusammen, dass du ihn weitergeben kannst.

  python diagnose.py PROJEKTORDNER

Enthält nur Zahlen, Versionen, Dateinamen des Werkzeugs und Fehlertypen. Keine Inhalte, keine Fragen,
keine Pfade, keine Namen von Quellen, Personen oder Projekten.
"""
import json, os, re, shutil, sqlite3, subprocess, sys
from pathlib import Path

VERSION = "1.0"
ROLLEN = ("architekt", "pruefer", "analyst", "entdecker", "bauer", "fragensteller", "gegenpruefer", "antworter", "einrichter", "aufbereiter")


def lies(p, sonst=None):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return sonst if isinstance(e, FileNotFoundError) else f"unlesbar ({type(e).__name__})"


def version(*befehl):
    prog = shutil.which(befehl[0])
    if not prog:
        return "nicht gefunden"
    try:
        t = subprocess.run([prog, *befehl[1:]], capture_output=True, encoding="utf-8", errors="replace", timeout=60).stdout or ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return type(e).__name__
    m = re.search(r"\d+(\.\d+)+", t)
    return m[0] if m else "unbekannt"


def anmeldung():
    try:
        t = subprocess.run([shutil.which("claude") or "claude", "auth", "status"], capture_output=True, encoding="utf-8", errors="replace", timeout=60).stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return "Anmeldung unbekannt"
    return "NICHT angemeldet" if '"loggedIn": false' in t else "angemeldet" if '"loggedIn": true' in t else "Anmeldung unbekannt"


def bauen(ziel, namen):
    """Baut das Netz und nennt bei Fehlern nur Fehlerart und Codestelle, nie die Meldung selbst."""
    env = {**os.environ, "PYTHONUTF8": "1", "NETZ_SPERRE": str(ziel), "PYTHONPATH": str(ziel / ".claude/sperre")}
    try:
        r = subprocess.run([sys.executable, "netz/netz.py", "baue"], cwd=ziel, capture_output=True, encoding="utf-8", errors="replace", timeout=3600, env=env)
    except subprocess.TimeoutExpired:
        return "länger als eine Stunde, abgebrochen"
    if r.returncode == 0:
        return "gelingt"
    stellen = [f"{Path(d).name}:{z}" for d, z in re.findall(r'File "([^"]+)", line (\d+)', r.stderr) if Path(d).name in ("netz.py", "zerlegen.py", "confluence.py")]
    stellen += [f"Adapter von {namen.get(d, 'unbekannter Quelle')}, Zeile {z}" for d, z in re.findall(r'File "[^"]*adapter[\\\\/]([^"\\\\/]+)\.py", line (\d+)', r.stderr)]
    stellen += [f"Adapter von {n} liefert nichts Gültiges" for q, n in namen.items() if f"Adapter {q} lieferte keinen" in r.stderr + r.stdout]
    kurz = re.search(r"FEHLER: (\w+) im Adapter (\w+), Zeile (\d+)", r.stderr)
    if kurz:
        return f"scheitert mit Code {r.returncode}, {kurz[1]}, Adapter von {namen.get(kurz[2], 'unbekannter Quelle')}, Zeile {kurz[3]}"
    art = re.findall(r"^([A-Za-z_.]*(?:Error|Exception|Interrupt|Lesesperre))\b", r.stderr, re.M)
    return f"scheitert mit Code {r.returncode}, {art[-1] if art else 'Meldung des Werkzeugs'}, {', '.join(stellen[-4:]) or 'ohne Codestelle'}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "netz/netz.py").exists():
        sys.exit("Aufruf: python diagnose.py PROJEKTORDNER")
    ziel = Path(sys.argv[1]).resolve()
    pruef, geheim = (ziel.parent / f"{ziel.name}-{x}" for x in ("pruefstand", "geheim"))
    cfg = lies(ziel / "team.json", {})
    print(f"# Diagnose Wissensnetz-Werkstatt {VERSION}\n")
    print(f"System: {sys.platform}, Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}, Git {version('git', '--version')}, "
          f"Claude Code {version('claude', '--version')} ({anmeldung()}), VS Code {version('code', '--version')}")
    if not isinstance(cfg, dict):
        sys.exit(f"team.json: {cfg}")
    namen = {q: f"Quelle {n}" for n, q in enumerate(cfg.get("rohdaten", {}), 1)}
    print(f"\nQuellen: {len(namen)}, freigegeben {len(cfg.get('freigabe', []))}, Rohbestand-Skript {'ja' if cfg.get('rohbestand_befehl') else 'nein'}")
    for q, n in namen.items():
        frei = q in cfg.get("freigabe", [])
        print(f"- {n}: {'freigegeben' if frei else 'gesperrt'}, Ordner {'da' if Path(cfg['rohdaten'][q]).is_dir() else 'FEHLT'}"
              + (f", Adapter {'da' if (ziel / 'netz/adapter' / f'{q}.py').exists() else 'FEHLT'}" if frei else ""))
    print(f"\nNetz bauen: {(bau := bauen(ziel, namen))}")
    if bau != "gelingt":
        print("Die folgenden Zahlen sind vom letzten gelungenen Stand:")
    try:
        datei = ziel / ".netz" / (ziel / ".netz/aktuell").read_text(encoding="utf-8").strip()
        db = sqlite3.connect(f"{datei.as_uri()}?mode=ro", uri=True)
        for q, k in db.execute("SELECT quelle, count(*) FROM satz GROUP BY quelle ORDER BY quelle").fetchall():
            print(f"- {namen.get(q, 'Themen' if q == 'thema' else 'weitere')}: {k} Datensätze")
        print("- Verbindungen: {}, abgelehnt: {}".format(db.execute("SELECT count(*) FROM kante").fetchone()[0],
                                                          db.execute("SELECT coalesce(sum(anzahl), 0) FROM abgelehnt").fetchone()[0]))
        n = db.execute("SELECT wert FROM info WHERE name='ungelesen'").fetchone()
        print(f"- Dateien, die kein Adapter liest: {len(json.loads(n[0])) if n else 0}")
        db.close()
    except (OSError, sqlite3.Error) as e:
        print(f"- Netz nicht lesbar ({type(e).__name__})")
    zeilen = lambda p: sum(1 for z in p.open(encoding="utf-8-sig") if z.strip()) if p.exists() else 0
    print(f"\nFragen: {zeilen(pruef / 'fragen.jsonl')} zum Üben, {zeilen(geheim / 'holdout.jsonl')} geheim, {zeilen(pruef / 'breite.jsonl')} erzeugt")
    hooks = json.dumps(lies(ziel / ".claude/settings.local.json", {}))
    wach = [r for r in ROLLEN if (ziel / ".netz/waechter" / r).exists()]
    print(f"Wächter: {'eingetragen' if 'waechter.py' in hooks else 'NICHT eingetragen'}, schon aktiv bei: {', '.join(wach) or 'keiner Rolle'}")
    laeufe = [lies(p, {}) for p in sorted((pruef / "ergebnisse").glob("runde-*.json"))]
    print(f"\nRunden: {len(laeufe)}")
    zahl = lambda x: x if isinstance(x, (int, float)) else "-"
    for s in [x for x in laeufe if isinstance(x, dict)][-5:]:
        print(f"- Runde {zahl(s.get('runde'))}: eigene {zahl(s.get('quote'))} %, geheim {zahl(s.get('holdout'))} %, Urteil {re.sub('[^A-Z]', '', str(s.get('urteil')))}, "
              f"technische Fehler {zahl(s.get('technische_fehler'))}, Verlust " + (", ".join(f"{k} {v}" for k, v in s.get("verlust", {}).items()) or "keiner"))
    print("\nDiese Ausgabe enthält keine Inhalte. Lies sie trotzdem durch, bevor du sie weitergibst.")


if __name__ == "__main__":
    main()
