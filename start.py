#!/usr/bin/env python3
"""Führt dich Schritt für Schritt von den Daten bis zum Start. Jederzeit abbrechbar: Neu gestartet geht es dort weiter.

  python start.py            fragt alles ab und zeigt danach, was du tun kannst
  python start.py ORDNER --daten PFAD --fragen PFAD     für einen eigenen Projektordner
"""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HIER = Path(__file__).resolve().parent
HEIM = Path(os.environ.get("WERKSTATT_HEIM") or Path.home())     # bewusst nicht unter Dokumente: Das liegt oft in OneDrive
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

    def aktualisieren(self):
        """Neues Werkzeug, altes Projekt: einspielen und Verbesserungen des Bauers behalten."""
        sys.path.insert(0, str(HIER))
        import installieren
        if installieren.veraltet(self.ziel) and ja("Das Werkzeug ist neuer als dein Projekt. Agenten beenden und jetzt aktualisieren?", True):
            r = subprocess.run([sys.executable, str(HIER / "installieren.py"), str(self.ziel), "--aktualisieren"],
                               capture_output=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
            if r.returncode:
                raise Stopp(r.stderr.strip() or r.stdout.strip())
            offen = re.findall(r"^Offen: (.*)$", r.stdout, re.M)
            for d in offen:
                self.notiz(f"In {d}.alt steht der Stand vor der Aktualisierung. Der Bauer soll seine Verbesserungen daraus wieder einbauen, danach messen.")
            print("Aktualisiert." + (" Der Architekt lässt frühere Verbesserungen des Bauers wieder einbauen." if offen else ""))
            self.speichern("Werkzeug aktualisiert")

    def notiz(self, text):
        """Auftrag des Nutzers, den der Architekt vor der nächsten Runde liest."""
        p = self.ziel / "wissen/NUTZER.md"
        p.parent.mkdir(exist_ok=True)
        with p.open("a", encoding="utf-8") as h:
            h.write(f"- {time.strftime('%Y-%m-%d %H:%M')} {text}\n")

    def speichern(self, text):
        self.lauf("git", "add", "-A")
        r = self.lauf("git", "commit", "-qm", text)
        if r.returncode and self.lauf("git", "status", "--porcelain").stdout.strip():
            raise Stopp("Git konnte nicht speichern: " + (r.stderr or r.stdout).strip()[-300:])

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
        quellen, p = {}, self.p_daten
        if not p:
            print("Zieh den Ordner mit deinen Daten in dieses Fenster. Am besten hat jede Quelle darin einen eigenen Unterordner.\n"
                  "Die Daten bleiben, wo sie sind, und werden nur gelesen.\n")
        while p or not self.p_daten:
            p = p or pfad("Datenordner" + (", leer = fertig" if quellen else ""), leer_ok=bool(quellen))
            if not p:
                break
            if in_(p, self.ziel) or in_(self.ziel, p):
                if self.p_daten:
                    raise Stopp("Der Datenordner überschneidet sich mit dem neuen Projekt.")
                print("  Dieser Ordner überschneidet sich mit dem neuen Projekt. Bitte nur die reinen Daten angeben.")
            else:
                self.erkenne(p, quellen)
            p = None
            if self.p_daten:
                break
        cfg.update(rohdaten={q: str(x) for q, x in quellen.items()}, altes_repo=str(self.p_alt) if self.p_alt else "")
        self.freigeben(cfg)

    def erkenne(self, p, quellen):
        """Jeder Unterordner ist eine Quelle, sonst der ganze Ordner."""
        inhalt = [x for x in sorted(p.iterdir()) if not x.name.startswith(".")]
        unter = [x for x in inhalt if x.is_dir()]
        for x in unter if len(unter) > 1 else [p]:
            if x in quellen.values():
                continue
            name = basis = re.sub(r"^[^a-z]+", "", re.sub(r"[^a-z0-9]+", "_", x.name.casefold()).strip("_"))[:28] or "quelle"
            n = 2
            while name in quellen or name in VERGEBEN:
                name, n = f"{basis}_{n}", n + 1
            quellen[name] = x
        lose = [x.name for x in inhalt if x.is_file()]
        if len(unter) > 1 and lose:
            print("  Diese Dateien liegen lose im Ordner und gehören zu keiner Quelle: " + ", ".join(lose[:10]) + (" ..." if len(lose) > 10 else ""))
            if not ja("  Ohne sie weitermachen?", True):
                raise Stopp("Leg sie in den Unterordner ihrer Quelle und starte dann neu.")

    def freigeben(self, cfg):
        """Fragt, was Claude lesen darf. Heikles ist nie vorgeschlagen."""
        quellen = {q: Path(x) for q, x in cfg["rohdaten"].items()}
        def heikel(q):                                      # auch, wenn nur der Inhalt danach aussieht
            return bool(HEIKEL.search(q) or HEIKEL.search(quellen[q].name)
                        or any(HEIKEL.search(x.name) for n, x in zip(range(2000), quellen[q].rglob("*"))))
        kritisch = {q for q in quellen if heikel(q)}
        print("Erkannte Quellen:")
        for q, x in quellen.items():
            print(f"  {q:<20} {'heikel ' if q in kritisch else '       '} {x}")
        vorschlag = cfg.get("freigabe") or [q for q in quellen if q not in kritisch]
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
        cfg["freigabe"] = frei
        schreib(self.team, cfg)
        print("Freigegeben: " + ", ".join(frei) + ". Gesperrt: " + (", ".join(q for q in quellen if q not in frei) or "keine"))

    # ---------- 4. Fragen ----------
    def fragen(self):
        if (self.pruef / "fragen.jsonl").exists() or (self.eingang.exists() and any(self.eingang.iterdir())):
            print("Fragen liegen schon im geschützten Ordner.")
            return
        cfg = lies(self.team)
        roh = [Path(p) for p in cfg["rohdaten"].values()]
        print("Zieh die Datei mit deinen Testfragen und Musterantworten in dieses Fenster, mindestens 8 Fragen, Format egal.\n"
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
                  "dann geht es hier von selbst weiter.\n\nOffen: " + kurz(fehler) + "\n")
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
            print("\nJetzt bereitet eine zweite, getrennte Session deine Fragen auf. Sie zeigt dir nur unklare Fälle und eine Stichprobe.\n\nOffen: " + kurz(fehler) + "\n")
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
        self.speichern("Einrichtung abgeschlossen")
        print("\nEine Probefrage mit dem echten Claude. Dabei prüfe ich auch, ob Claude Code die Sperren wirklich lädt. Das dauert ein bis zwei Minuten ...")
        ok, t = self.stand("pruefen")
        if not ok and "lädt den Wächter nicht" in t and ja("Claude Code vertraut dem Projektordner noch nicht. Ich öffne es: Vertrauen bestätigen, dann /exit. Bereit?", True):
            subprocess.run(claude(), cwd=self.ziel)
            ok, t = self.stand("pruefen")
        if not ok:
            raise Stopp("Die Probefrage klappt noch nicht.\n" + t[-800:])
        print(t)
        (self.ziel / ".netz/fertig").write_text("", encoding="utf-8")
        print(f"""
=== Alles bereit ===

In VS Code Strg+Umschalt+B drücken (Mac: Cmd+Umschalt+B). Fünf Agenten öffnen sich, der Architekt misst den Ausgangswert
und führt eine Runde durch. Danach fragt er dich, wie es weitergeht. Fragt ein Terminal, ob du dem Ordner vertraust: ja.""")
        self.vscode()

    def vscode(self):
        code = shutil.which("code")
        if not code:
            print(f"VS Code öffnen und diesen Ordner wählen: {self.ziel}")
        elif not os.environ.get("WERKSTATT_CLAUDE") and ja("\nVS Code jetzt öffnen?", True):
            subprocess.run([code, str(self.ziel)])

    # ---------- Menü ----------
    def einrichten(self):
        for n, text, tu in ((3, "Daten", self.daten), (4, "Fragen", self.fragen), (5, "Anschließen", self.anschliessen), (6, "Prüfen und starten", self.abschluss)):
            titel(n, text)
            tu()

    def fragen_stellen(self):
        """Der Alltag: fragen, Antwort mit Belegen lesen, sagen ob sie stimmt. Daraus lernt das Netz."""
        print("Ich prüfe, ob es neue Daten gibt ...")
        ok, t = self.python("netz/netz.py", "frisch")
        print(t.splitlines()[-1] if ok else "Die neuen Daten ließen sich nicht einlesen, ich nutze den letzten Stand. Grund: " + kurz(t)[-300:])
        while True:
            f = frage("\nDeine Frage (leer = Schluss)")
            if not f:
                return
            print("Ich untersuche das. Einfache Fragen dauern ein bis zwei Minuten, große bis zu zehn ...")
            r = subprocess.run([sys.executable, "netz/antworten.py"], cwd=self.ziel, input=json.dumps({"frage": f, "hinweise": self.hinweise(f)}), capture_output=True, encoding="utf-8",
                               errors="replace", env={**os.environ, "PYTHONUTF8": "1", "WISSEN_KEIN_PROTOKOLL": "1"})
            if r.returncode:
                print("Das hat nicht geklappt. " + kurz(r.stderr.strip())[-400:])
                continue
            e = json.loads(r.stdout)
            print("\n" + e["antwort"])
            if e["belege"]:
                print("\nBelege:")
                for b in e["belege"]:
                    print(f"  {b.get('id')}: „{str(b.get('zitat', ''))[:200]}“")
            if e["zitatfehler"]:
                print("\nVorsicht: Nicht jeder Beleg hält der Prüfung stand. " + "; ".join(e["zitatfehler"])[:400])
            self.rueckmeldung(f, e)

    def hinweise(self, f):
        """Frühere Berichtigungen und bestätigte Untersuchungen zu ähnlichen Fragen. Sie liegen beim Prüfstand, damit kein Agent sie beim Verbessern abschreibt."""
        p, w = self.pruef / "korrekturen.jsonl", lambda t: {x for x in re.findall(r"\w{4,}", t.casefold())}
        alle = [json.loads(z) for z in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []
        nah = sorted(((len(w(f) & w(k["frage"] + " " + k["richtig"])), n, k) for n, k in enumerate(alle)), reverse=True, key=lambda x: x[:2])
        falsch = [k for treffer, _, k in nah if treffer >= 2 and "quellen" not in k]
        # lange Antworten treffen leicht zufällig, darum zählt dort die Frage mit
        befund = [k for treffer, _, k in nah if "quellen" in k and (treffer >= 4 or treffer >= 2 and w(f) & w(k["frage"]))]
        return falsch[:5] + befund[:2]

    def lernen(self, e):
        """Verbindungen, die beim Antworten gelesen und bestätigt wurden, kennt das Netz ab jetzt."""
        if not e.get("verbindungen"):
            return
        r = subprocess.run([sys.executable, "netz/netz.py", "merke"], cwd=self.ziel, input=json.dumps(e["verbindungen"]), capture_output=True, encoding="utf-8",
                           errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
        if r.returncode == 0:
            print(r.stdout.strip())
            self.lauf("git", "add", "netz/gelernt.json")
            self.lauf("git", "commit", "-qm", "Verbindungen gelernt", "--", "netz/gelernt.json")

    def rueckmeldung(self, f, e):
        a = ""
        while a not in ("j", "ja", "n", "nein", "leer"):
            a = frage("\nStimmt das? (j/n, leer = weiß nicht)", "leer").casefold()
        if a[0] != "n":                                    # aus einer falschen Antwort wird nichts gelernt
            self.lernen(e)
        if a == "leer":
            return
        if a[0] == "j" and not e["gefunden"]:
            print("Gut. Das merke ich mir nicht als Testfrage, denn morgen kann es in den Daten stehen.")
            return
        richtig, quellen = e["antwort"] if e["gefunden"] else None, e["quellen"] if e["gefunden"] and not e["zitatfehler"] else []
        if a[0] == "j" and quellen:                        # Ausgangspunkt für die nächste ähnliche Frage
            with (self.pruef / "korrekturen.jsonl").open("a", encoding="utf-8") as h:
                h.write(json.dumps({"am": time.strftime("%d.%m.%Y"), "frage": f, "richtig": richtig[:3000], "quellen": quellen[:15]}, ensure_ascii=False) + "\n")
        if a[0] == "n":
            richtig, quellen = frage("Was ist richtig? (leer = überspringen)"), []
            if not richtig:
                return
            with (self.pruef / "korrekturen.jsonl").open("a", encoding="utf-8") as h:
                h.write(json.dumps({"am": time.strftime("%d.%m.%Y"), "frage": f, "richtig": richtig}, ensure_ascii=False) + "\n")
            ort = frage("Wo steht das? Ticket, Link oder Kennung (leer = weiß nicht, nirgends = steht in keiner Quelle)").strip()
            if ort.casefold() == "nirgends":
                print("Ich merke mir deine Angabe für ähnliche Fragen. Halt es am besten auch in deinen Notizen fest, dann wird es ein echter Beleg.")
                return
            if ort:
                ok, t = self.python("netz/netz.py", "kennung", ort)
                if ok:
                    quellen = [t]
                else:
                    print("Diese Stelle kennt das Netz nicht. Ich merke mir nur die Antwort.")
        r = subprocess.run([sys.executable, str(self.pruef / "pruefstand.py"), "rueckmeldung"], cwd=self.ziel, capture_output=True, encoding="utf-8", errors="replace",
                           input=json.dumps({"frage": f, "richtig": richtig, "quellen": quellen}), env={**os.environ, "PYTHONUTF8": "1"})
        print(r.stdout.strip() or "Das konnte ich mir nicht merken. " + kurz(r.stderr.strip())[-300:])
        if a[0] == "n" and not r.returncode:                # ohne Inhalt, denn das liest auch der Bauer
            self.notiz("Im Alltag war eine Antwort falsch, sie ist jetzt eine Testfrage. Bitte in der nächsten Runde messen und die Ursache suchen lassen.")

    def neue_daten(self):
        print("Leg neue Exporte in den Ordner ihrer Quelle, als neue Datei oder neuen Unterordner. Alte bitte nicht löschen,\ndas Netz wird immer aus allem neu gebaut.\n")
        for q, x in lies(self.team)["rohdaten"].items():
            print(f"  {q:<20} {x}")
        if ja("\nLiegt alles bereit?", True):
            self.daten()
            self.anschliessen()
            self.notiz("Neue Daten sind da. Bitte ohne Codeänderung messen und annehmen, dann weiterarbeiten.")
            self.abschluss()

    def freigabe_aendern(self):
        self.freigeben(lies(self.team))
        self.notiz("Die Freigaben haben sich geändert. Bitte ohne Codeänderung messen und annehmen, dann weiterarbeiten.")
        self.anschliessen()
        self.abschluss()

    def verbrauch(self):
        print(self.stand("runde", "--nur-schaetzen")[1])
        stufen = {"Sparsam": (10, 8), "Normal": (15, 15), "Gründlich, misst jede Runde alle Fragen": (0, 15)}
        w = waehle("Wie viel darf eine Runde verbrauchen?", list(stufen))
        fragen, stuecke = stufen[w]
        schreib(self.team, {**lies(self.team), "hoechstens_fragen_pro_runde": fragen, "sichten_pro_auftrag": stuecke})
        self.speichern("Verbrauch eingestellt")
        print("Gespeichert, gilt ab der nächsten Runde.")

    def neue_fragen(self):
        print("Claude denkt sich Fragen zu deinen Daten aus, eine unabhängige Session prüft sie. Das lohnt sich, wenn deine eigenen gelöst sind.")
        if ja("Starten?", True):
            r = subprocess.run([sys.executable, str(self.pruef / "pruefstand.py"), "neue-fragen"], cwd=self.ziel, env={**os.environ, "PYTHONUTF8": "1"})
            if r.returncode == 0:
                self.notiz("Es gibt ein neues Fragenpaket. Bitte ohne Codeänderung messen und annehmen, dann weiterarbeiten.")

    def problem(self):
        print("Ich sammle Zahlen und Fehlerarten, keine Inhalte ...")
        r = subprocess.run([sys.executable, str(HIER / "diagnose.py"), str(self.ziel)], capture_output=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONUTF8": "1"})
        print(r.stdout + r.stderr)
        (HIER / "diagnose.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
        text = frage("Was ist passiert? Ein Satz genügt, leer = nur ansehen")
        if text:
            subprocess.run([*claude(), "--strict-mcp-config", f"Der Nutzer braucht Hilfe mit dem Projekt {self.ziel}. Der Zustand steht in diagnose.txt. Problem: {text}"], cwd=HIER)


def kurz(t):
    """Für Menschen: ohne Python-Innereien, nur die letzte Zeile mit dem Grund."""
    return "Ein Skript läuft noch nicht durch. " + t.strip().splitlines()[-1][:300] if "File \"" in t else t


def waehle(text, punkte):
    print("\n" + text + "\n")
    for n, p in enumerate(punkte, 1):
        print(f"  {n}  {p}")
    while True:
        a = frage("\nNummer", "1")
        if a.isdigit() and 1 <= int(a) <= len(punkte):
            return punkte[int(a) - 1]


# ---------- 1. Voraussetzungen ----------
def pfade_auffrischen():
    dazu = [Path(sys.executable).parent, Path.home() / ".local/bin"]     # die Agenten rufen "python" auf
    if os.name == "nt":
        import winreg
        for wurzel, ort in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"), (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(wurzel, ort) as k:
                    dazu += [Path(os.path.expandvars(x)) for x in winreg.QueryValueEx(k, "Path")[0].split(";") if x.strip()]
            except OSError:
                pass
        dazu += [Path(os.environ.get(v, "")) / o for v, o in (("APPDATA", "npm"), ("LOCALAPPDATA", "Microsoft/WinGet/Links"), ("LOCALAPPDATA", "Programs/Microsoft VS Code/bin"),
                                                             ("ProgramFiles", "Git/cmd"), ("ProgramFiles", "Microsoft VS Code/bin")) if os.environ.get(v)]
    jetzt = os.environ.get("PATH", "").split(os.pathsep)
    vorn = [str(dazu[0])] if str(dazu[0]) not in jetzt[:1] else []       # vor den Platzhalter aus dem Microsoft Store
    os.environ["PATH"] = os.pathsep.join(vorn + jetzt + [str(x) for x in dazu[1:] if str(x) not in jetzt and x.is_dir()])


def besorge(name, was, paket, link):
    """Findet ein Programm oder bietet an, es zu installieren."""
    pfade_auffrischen()
    if shutil.which(name):
        return True
    winget = shutil.which("winget") if os.name == "nt" else None
    if winget and ja(f"{was} fehlt. Jetzt installieren?", True):
        subprocess.run([winget, "install", "-e", "--id", paket])
        pfade_auffrischen()
        if shutil.which(name):
            return True
        print("Das hat nicht geklappt. Vielleicht installiert in deiner Firma nur die IT Programme.")
    print(f"{was} bitte installieren oder bei der IT anfragen: {link}")
    return False


def voraussetzungen():
    c, da = claude(), True
    if not os.environ.get("WERKSTATT_CLAUDE"):
        da = besorge("git", "Git", "Git.Git", "https://git-scm.com") & besorge("claude", "Claude Code als Kommandozeile", "Anthropic.ClaudeCode", "https://code.claude.com/docs/en/setup")
        besorge("code", "VS Code", "Microsoft.VisualStudioCode", "https://code.visualstudio.com")
        c = claude()
    try:
        r = subprocess.run([shutil.which("python") or "python", "-c", "print(6*7)"], capture_output=True, encoding="utf-8", errors="replace").stdout.strip()
    except OSError:
        r = ""
    if r != "42":
        da = False
        print("Den Befehl python gibt es auf diesem Rechner nicht, die Agenten brauchen ihn. Bitte Python neu installieren: https://www.python.org/downloads")
    if not da:
        raise Stopp("Sobald alles da ist, einfach neu starten.")
    stand = lambda *a: subprocess.run([*c, *a], capture_output=True, encoding="utf-8", errors="replace").stdout or ""
    zahl = lambda: (re.search(r"(\d+)\.(\d+)\.(\d+)", stand("--version")) or [None])
    alt = lambda m: m[0] and tuple(map(int, m.groups())) < MINDEST
    if alt(zahl()) and ja("Claude Code ist zu alt. Jetzt aktualisieren?", True):
        subprocess.run([*c, "update"])
        if alt(zahl()) and shutil.which("winget"):
            subprocess.run([shutil.which("winget"), "upgrade", "-e", "--id", "Anthropic.ClaudeCode"])
    if alt(zahl()):
        raise Stopp(f"Claude Code ist zu alt, nötig ist {'.'.join(map(str, MINDEST))}. Vielleicht kann in deiner Firma nur die IT es aktualisieren.")
    def draussen():
        t = stand("auth", "status")
        return '"loggedIn": false' in t and '"apiProvider": "firstParty"' in t      # andere Zugänge der Firma prüft erst die Probefrage
    if draussen() and ja("Du bist bei Claude Code nicht angemeldet. Jetzt mit dem Konto deines Arbeitgebers anmelden?", True):
        subprocess.run([*c, "auth", "login"])
    if draussen():
        raise Stopp("Ohne Anmeldung geht es nicht weiter. Starte neu, sobald du dich anmelden kannst.")
    print("Alles da.")


def menue(e):
    e.aktualisieren()
    punkte = {"Frage stellen": e.fragen_stellen, "Agenten starten": e.vscode, "Neue Daten einlesen": e.neue_daten, "Freigaben ändern": e.freigabe_aendern,
              "Verbrauch einstellen": e.verbrauch, "Neue Testfragen erzeugen": e.neue_fragen, "Es klemmt: Claude um Hilfe bitten": e.problem}
    print(f"Projekt: {e.ziel}")
    punkte[waehle("Was möchtest du tun?", list(punkte))]()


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
        ziel, demo = Path(a.projekt.strip("\"'")).expanduser().resolve() if a.projekt else None, None
        if not ziel:
            eigen, probe = HEIM / "Wissensnetz", HEIM / "Wissensnetz-Demo"
            fertig = [p for p in (eigen, probe) if (p / ".netz/fertig").exists()]
            if a.daten or ((eigen / "netz/netz.py").exists() and eigen not in fertig):
                ziel, demo = eigen, False                   # angefangene Einrichtung geht vor
            elif not fertig:
                demo = waehle("Womit möchtest du anfangen?", ["Ausprobieren mit künstlichen Daten (empfohlen)", "Gleich mit eigenen Daten"]).startswith("Aus")
                ziel = probe if demo else eigen
            elif eigen not in fertig:
                w = waehle("Was möchtest du tun?", ["Demo weiter ansehen", "Eigene Daten einrichten"])
                ziel, demo = (probe, True) if w.startswith("Demo") else (eigen, False)
            else:
                ziel = eigen
            if ziel in fertig and not a.daten:
                return menue(Einrichtung(ziel))
        e = Einrichtung(ziel, a.daten, a.fragen, a.altes_repo)
        if re.search(r"onedrive|dropbox|google drive|icloud", str(ziel), re.I) and not ja(
                "Dieser Ordner wird vermutlich in eine Cloud hochgeladen, samt Netz und Fragen. Trotzdem hier anlegen?", False):
            raise Stopp("Bitte einen Ordner ohne Cloud-Abgleich wählen, unter Windows etwa: python start.py C:\\netz")
        if (ziel / "netz/netz.py").exists():
            print("Projekt gefunden, ich mache dort weiter.")
            e.aktualisieren()
        else:
            e.anlegen(demo if demo is not None else not a.daten and ja("Zuerst mit künstlichen Daten ausprobieren? Empfohlen beim ersten Mal", True))
        e.einrichten()
    except (Stopp, KeyboardInterrupt) as x:
        print(f"\n{x or 'Abgebrochen.'}")
        if e and (e.ziel / "netz/netz.py").exists():
            rest = "".join(f' --{n} "{w}"' for n, w in (("daten", a.daten), ("fragen", a.fragen), ("altes-repo", a.altes_repo)) if w and "anderen Daten" not in str(x))
            if a.projekt or rest:
                print(f'\nWeitermachen: python "{HIER / "start.py"}" "{e.ziel}"{rest}')
            else:
                print("\nWeitermachen: einfach neu starten.")
        sys.exit(1)


if __name__ == "__main__":
    main()
