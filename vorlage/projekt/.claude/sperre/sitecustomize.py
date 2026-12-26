"""Lesesperre für Python-Code der Werkstatt.

Python lädt diese Datei von selbst, sobald ihr Ordner in PYTHONPATH steht. Aktiv ist sie nur mit NETZ_SPERRE=<Projektordner>.
Das setzen die Bauer-Session (.vscode/tasks.json) und der Prüfstand für alles, was er aufruft. Damit kommt auch Code, den der
Bauer geschrieben hat, weder beim Testen noch beim Messen an Testfragen, gesperrte Quellen oder das Internet.
Schützt vor Versehen und Abkürzungen, nicht vor gezielten Angriffen.
"""
import os, sys


def _einrichten(projekt):
    import json
    voll = lambda p: os.path.normcase(os.path.realpath(p))
    projekt = voll(projekt)
    pruef, geheim = projekt + os.path.normcase("-pruefstand"), projekt + os.path.normcase("-geheim")
    with open(os.path.join(projekt, "team.json"), encoding="utf-8-sig") as f:
        cfg = json.load(f)
    zu = [geheim, *(voll(o) for o in cfg.get("gesperrte_orte", [])),
          *(voll(os.path.join(projekt, p)) for q, p in cfg.get("rohdaten", {}).items() if q not in cfg.get("freigabe", []))]
    drin = lambda p, o: p == o or p.startswith(o.rstrip("\\/") + os.sep)

    def pruefe(p):
        if isinstance(p, int) or p is None:
            return
        p = voll(os.fsdecode(p))
        if any(drin(p, o) for o in zu) or (drin(p, pruef) and not p.endswith((".py", ".pyc", "__pycache__")) and p != pruef):
            raise PermissionError("Lesesperre: Dieser Ort ist für die Werkstatt gesperrt.")

    def horch(name, args):
        if name in ("open", "os.listdir", "os.scandir", "sqlite3.connect", "shutil.copyfile"):
            a = args[0] if args else None
            if name == "sqlite3.connect" and isinstance(a, (str, bytes)):
                a = os.fsdecode(a)
                if a.startswith("file:"):
                    from urllib.parse import unquote
                    from urllib.request import url2pathname
                    a = url2pathname(unquote(a[5:].split("?")[0]).replace("///", "/", 1) if os.name != "nt" else a[5:].split("?")[0])
                if a in ("", ":memory:"):
                    return
            pruefe(a if a is not None else ".")
        elif name in ("os.rename", "os.link", "os.symlink"):
            pruefe(args[0]), pruefe(args[1])
        elif name == "socket.connect":
            ziel = args[1]
            if isinstance(ziel, tuple) and str(ziel[0]) not in ("127.0.0.1", "::1", "localhost"):
                raise PermissionError("Lesesperre: Die Werkstatt baut keine Verbindungen ins Netzwerk auf.")
        elif name in ("os.system", "ctypes.dlopen") and name == "os.system":
            raise PermissionError("Lesesperre: os.system ist gesperrt.")
        elif name == "subprocess.Popen":
            befehl = args[1] if isinstance(args[1], (list, tuple)) else str(args[1]).split()
            prog = os.path.basename(os.fsdecode(args[0] or (befehl[0] if befehl else ""))).casefold()
            if not prog.startswith(("python", "claude", "git", "node", "py.exe", "cmd")):
                raise PermissionError(f"Lesesperre: Programm {prog} ist gesperrt.")

    sys.addaudithook(horch)


if os.environ.get("NETZ_SPERRE"):
    try:
        _einrichten(os.environ["NETZ_SPERRE"])
    except Exception as e:                        # im Zweifel gar nicht erst laufen
        sys.stderr.write(f"Lesesperre konnte nicht gesetzt werden: {type(e).__name__}: {e}\n")
        sys.stderr.flush()
        os._exit(3)
