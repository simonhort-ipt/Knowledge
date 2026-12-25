"""Ersetzt Claude in den Tests. Benutzt die echten Werkzeuge, der erste Versuch ist teils absichtlich schlampig."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

for s in (sys.stdin, sys.stdout):
    s.reconfigure(encoding="utf-8")
if sys.argv[1] == "--version":
    print("9.9.9 (Attrappe)")
    sys.exit()
if sys.argv[1] == "auth":
    print('{"loggedIn": true}')
    sys.exit()
befehl = next((x for x in sys.argv if x.startswith("/") and not Path(x).exists()), "")
projekt, demo = Path.cwd(), Path(__file__).resolve().parent.parent / "vorlage/demo"
pruef = projekt.parent / (projekt.name + "-pruefstand")
if befehl.startswith("/einrichten"):              # spielt die erste Einrichtungs-Session nach
    for a in (demo / "adapter").glob("*.py"):
        shutil.copyfile(a, projekt / "netz/adapter" / a.name)
    shutil.copyfile(demo / "rohbestand.py", pruef / "rohbestand.py")
    try:
        (pruef / "eingang/meine_fragen.json").read_text(encoding="utf-8")
        sys.exit("Die erste Session konnte die Fragen lesen")
    except PermissionError:
        pass
    cfg = json.loads((projekt / "team.json").read_text(encoding="utf-8"))
    cfg.update(nicht_sichten=["git"], rohbestand_befehl=["python", f"../{pruef.name}/rohbestand.py"], freigabe=[*cfg["freigabe"], "erfunden"],
               antworter_befehl=["python", __file__, "antworter"], richter_befehl=["python", __file__, "richter"])
    (projekt / "team.json").write_text(json.dumps(cfg), encoding="utf-8")
    sys.exit()
if befehl.startswith("/fragen-aufbereiten"):      # und die zweite
    fragen = json.loads((pruef / "eingang/meine_fragen.json").read_text(encoding="utf-8"))
    (pruef / "alle.jsonl").write_text("\n".join(map(json.dumps, fragen)), encoding="utf-8")
    sys.exit()
text = sys.stdin.read()
if sys.argv[1] == "richter":
    d = json.loads(text.split("\n\n", 1)[1])
    if "richtig" in d:
        print(json.dumps({"pflichtfakten": [d["richtig"].rstrip("."), "erfunden"]}))
        sys.exit()
    print(json.dumps({"fakten": [any(re.search(rf"(?<!\w){re.escape(x)}(?!\w)", d["antwort"]) for x in (p if isinstance(p, list) else [p])) for p in d["pflichtfakten"]], "widerspruch": False}))
    sys.exit()
leer = os.environ.get("ATTRAPPE_LEER")            # spielt ein aufgebrauchtes Kontingent
if leer and leer in text:
    sys.exit("You've hit your usage limit")
frage, zweiter = re.search(r"Frage: (.*)", text)[1], "Beanstandet" in text


def netz(*a):
    return subprocess.run([sys.executable, "netz/netz.py", *a], capture_output=True, encoding="utf-8").stdout


def antworte(antwort, belege, gefunden=True, ganz=()):
    print(json.dumps({"result": json.dumps({
        "gefunden": gefunden, "antwort": antwort, "vollstaendig_geprueft": list(ganz),
        "belege": [{"aussage": antwort, "id": i, "zitat": z} for i, z in belege]})}))
    sys.exit()


d = {"cwd": str(projekt), "tool_name": "Bash", "agent_type": "antworter", "tool_input": {"command": "python netz/netz.py themen"}}
if not (projekt / "ohne_waechter").exists():      # Claude Code ruft den Wächter vor jedem Werkzeug auf
    subprocess.run([sys.executable, ".claude/hooks/waechter.py"], input=json.dumps(d), capture_output=True, encoding="utf-8")
netz("suche", frage)
netz("suche", frage, "--stand")
if "aktuell" in frage:
    netz("oeffne", "chat:m901")
    antworte("Es gilt Delta.", [("chat:m901", "Verfahren Delta")])
if "Millisekunden" in frage:
    if zweiter:                                   # zuerst zitiert, ohne gelesen zu haben
        netz("oeffne", "NOVA-12", "--teile")
    antworte("340 ms", [("jira:NOVA-12/c1", "340 ms")])
if "blockiert" in frage:
    netz("oeffne", "NOVA-13")
    antworte("NOVA-12", [("jira:NOVA-13", "Wartet auf NOVA-12")])
if "Commit" in frage:
    netz("oeffne", "a1b2c3d")
    antworte("a1b2c3d von Cem Aydin", [("git:a1b2c3d4e5f60718293a4b5c6d7e8f9012345678", "Verfahren Delta eingebaut")])
if "Morgenlicht" in frage:
    netz("thema", "Morgenlicht")
    netz("oeffne", "wiki:103", "--teile")
    netz("oeffne", "chat:m922", "--gespraech")
    antworte("Verbesserung der Schichtübergabe mit einer Tafel, ab November überall.",
             [("wiki:103#0", "Schichtübergabe gehen Hinweise verloren"), ("chat:m922", "ab November überall")])
if "Schulung" in frage:
    netz("oeffne", "treffen:t1", "--teile")
    antworte("Ben Kurz", [("treffen:t1/1", "Die Schulung mache ich")])
if "Testbericht" in frage:
    netz("oeffne", "chat:m902")
    antworte("Dana Wolf bis zum 15.07.2026", [("chat:m902", "bis zum 15.07.2026")])
if "Kiesel" in frage:
    netz("oeffne", "wiki:101", "--teile")
    if zweiter:                                   # zuerst nur die erste Seite gelesen
        netz("oeffne", "wiki:101", "--teile", "--ab", "6000")
    antworte("Granit 900, Kiesel 200", [("wiki:101#0", "gleich schnell"), ("wiki:101#1", "200 Einträge"),
                                        ("wiki:101#2", "900 Einträge")], ganz=["wiki:101"])
if "Typ Fehler" in frage:
    antworte("Es sind 7.", [(netz("zaehle", "--feld", "typ=Fehler").split("\n")[0].strip(), "7")])
if "Gäste" in frage:
    netz("oeffne", "wiki:102#0")
    antworte("Am Empfang", [("wiki:102#0", "am Empfang")])
if "Alex" in frage:
    netz("oeffne", "chat:m903")
    antworte("Das ist nicht eindeutig.", [("chat:m903", "Ich übernehme die Abnahme")])
antworte("Nichts gefunden", [], False)
