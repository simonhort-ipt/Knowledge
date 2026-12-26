#!/usr/bin/env python3
"""Wissensnetz: ein lokales Netz aus Datensätzen und Verbindungen, in einer SQLite-Datei.

  baue                          Netz aus den Rohdaten vollständig neu bauen
  suche TEXT [--stand]          Suchen, --stand bevorzugt Neues. Filter siehe unten
  zaehle [--gruppe FELD]        Exakt zählen
  oeffne ID [--teile] [--ab N]  Datensatz lesen, --teile mit allen Unterteilen
  oeffne ID --umfeld N          Datensatz mit N Nachbarn davor und danach (Gesprächsverlauf)
  oeffne ID --gespraech         Das ganze Gespräch, zu dem eine Nachricht gehört
  themen                        Alle bekannten Vorhaben und Themen mit Umfang und letzter Aktivität
  thema NAME                    Verlauf eines Themas über alle Quellen
  sichte [--quelle Q]           Nächstes noch ungelesenes Stück aus den Daten, für den Entdecker
  entdecke                      Begriffe, die sich häufen, aber noch zu keinem Thema gehören
  verbinde ID [--tiefe 1-3]     Verbindungen mit Begründung zeigen
  register [WORT] [--art A]     Wer ist verantwortlich, was wurde entschieden (aus register.py)
  zustand                       Was ist verknüpft, was noch nicht?
  stichprobe [N]                Zufällige Verbindungen zum Nachprüfen
  ids [--ort] [--zufall N]      Alle IDs oder N zufällige, gleichmäßig je Quelle, optional mit Fundstelle

Filter für suche und zaehle: --quelle --art --projekt --autor --feld NAME=WERT --text
  --von --bis (letzte Änderung) --angelegt-von --angelegt-bis (Entstehung). Gruppen auch: monat, angelegt
Nur Python-Standardbibliothek. Kein Modellaufruf, nichts verlässt den Rechner.
"""
import argparse, hashlib, heapq, importlib.util, json, math, os, random, re, sqlite3, sys, time, traceback, unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
PROJEKT = HIER.parent
SPEICHER = PROJEKT / ".netz"
KLASSEN = {"massgeblich", "diskussion", "abgeleitet", "kuratiert"}
SEITE = 6000
# Zusammenhang einer Nachricht, nur zum Suchen: beantwortete Nachricht, kurz davor Geschriebenes, Name von Chat oder Kanal.
# Das Gewicht sagt, wie viel ein Begriff dort zählt, verglichen mit 1 im eigenen Text
ZUSAMMENHANG = {"bezug": 0.6, "davor": 0.4, "sammelstelle": 0.2}
DAVOR_ZAHL, DAVOR_MINUTEN = 3, 30
SCHLUESSEL = re.compile(r"\b[A-Z][A-Z0-9_]{1,14}-\d{1,7}\b")
URL = re.compile(r"https?://[^\s<>\"')\]]+")
SHA = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
STOPP = set("""der die das den dem des ein eine einer eines einem einen und oder aber ist sind war waren wird werden wurde
wurden hat haben hatte mit von vom zu zum zur im in am an auf aus bei für fuer nach über ueber um als auch noch nur nicht was
wer wie wo wann warum welche welcher welches wieviel viele es er sie wir ihr ich man sich dass wenn dann denn so
the a an of to in on for and or is are was were be been with by from at as it this that what who when which how""".split())


class Fehler(Exception):
    pass


def config():
    return json.loads((PROJEKT / "team.json").read_text(encoding="utf-8-sig"))


def ausgabe(text):
    """EINZIGE Stelle, an der Inhalte das Netz verlassen. Hier kommt eine spätere Pseudonymisierung hin."""
    print(text)


def protokoll(eintrag):
    ziel = os.environ.get("NETZ_PROTOKOLL")
    if ziel:
        with open(ziel, "a", encoding="utf-8") as f:
            f.write(json.dumps(eintrag, ensure_ascii=False) + "\n")


KOMBI = re.compile("[\u0300-\u036f\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f]")


def falte(s):
    s = str(s).casefold()
    if s.isascii():
        return s
    return KOMBI.sub("", unicodedata.normalize("NFKD", s))


def zeitwert(z):
    """ISO-Zeit nach UTC, damit Quellen mit verschiedenen Zeitzonen richtig sortiert werden."""
    if not z:
        return ""
    t = datetime.fromisoformat(re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", str(z).replace("Z", "+00:00")))
    return (t.astimezone(timezone.utc).replace(tzinfo=None) if t.tzinfo else t).isoformat(timespec="seconds")


# ---------- Bauen ----------
def pruefe_satz(s, quelle):
    if not isinstance(s, dict) or not str(s.get("id", "")).startswith(quelle + ":"):
        return "id fehlt oder beginnt nicht mit der Quelle"
    if s.get("klasse") not in KLASSEN:
        return "klasse ungültig"
    if not s.get("art") or not s.get("ort"):
        return "art oder ort fehlt"
    if not isinstance(s.get("text"), str) or not (s["text"].strip() or s.get("titel")):
        return "text fehlt"
    try:
        zeitwert(s.get("zeit")), zeitwert(s.get("geaendert"))
    except (ValueError, TypeError):
        return "zeit ist kein ISO-Datum"
    return None


def lade_adapter(quelle):
    p = HIER / "adapter" / f"{quelle}.py"
    if not p.exists():
        raise Fehler(f"Adapter fehlt: netz/adapter/{quelle}.py")
    if str(HIER) not in sys.path:                 # Adapter dürfen confluence.py und zerlegen.py benutzen
        sys.path.insert(0, str(HIER))
    spec = importlib.util.spec_from_file_location("adapter_" + quelle, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def norm_url(u):
    seite = re.search(r"[?&]pageId=(\d+)", u, re.I)      # alte Confluence-Adressen unterscheiden sich nur darin
    return re.sub(r"[?#].*$", "", u).rstrip("/.,;:").casefold() + (f"?pageid={seite[1]}" if seite else "")


def norm_name(n):
    n = re.sub(r"\s+", " ", str(n)).strip()
    if n.count(",") == 1:
        a, b = n.split(",")
        n = f"{b.strip()} {a.strip()}"
    return n.casefold()


GELESEN = None                                    # während des Bauens: alle geöffneten Dateien


def _merke(ereignis, werte):
    if GELESEN is not None and ereignis in ("open", "sqlite3.connect") and werte and isinstance(werte[0], (str, os.PathLike)):
        GELESEN.add(os.path.normcase(os.path.abspath(os.fspath(werte[0]))))


def ungelesen(quelle, ordner):
    """Dateien, die kein Adapter geöffnet hat: So fallen neue Exporte auf, die niemand liest."""
    if ordner.is_file():
        return []
    return [f"{quelle}: {p.relative_to(ordner).as_posix()}" for p in sorted(ordner.rglob("*"))
            if p.is_file() and not any(t.startswith(".") for t in p.relative_to(ordner).parts) and os.path.normcase(os.path.abspath(p)) not in GELESEN]


def fingerabdruck(cfg):
    """Zwei Kennzeichen: Stand der freigegebenen Rohdaten und Stand von allem, woraus das Netz entsteht."""
    def zeilen(name, ort):
        for p in [ort] if ort.is_file() else sorted(ort.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                s = p.stat()
                yield f"{name}|{p.relative_to(ort).as_posix()}|{s.st_size}|{s.st_mtime_ns}"
    kurz = lambda z: hashlib.sha256("\n".join(z).encode()).hexdigest()[:16]
    daten = kurz(z for q in sorted(cfg.get("freigabe", [])) for z in zeilen(q, (PROJEKT / cfg["rohdaten"][q]).resolve()))
    return {"daten": daten, "alles": kurz([daten, json.dumps(cfg.get("gespraech_pause_stunden")), *zeilen("netz", HIER)])}


def frisch():
    """Baut nur, wenn sich Daten oder Code geändert haben. True, wenn neu gebaut wurde."""
    try:
        db = oeffne_db()
        alt = db.execute("SELECT wert FROM info WHERE name='alles'").fetchone()
        db.close()
        if alt and alt["wert"] == fingerabdruck(config())["alles"]:
            print("Netz ist aktuell.")
            return False
    except (Fehler, sqlite3.Error):
        pass
    baue()
    return True


def baue():
    cfg, start = config(), time.time()
    SPEICHER.mkdir(exist_ok=True)
    datei = SPEICHER / f"netz-{time.time_ns()}.db"
    db = sqlite3.connect(datei)
    try:
        stand = fingerabdruck(cfg)               # vor dem Lesen: Was sich währenddessen ändert, fällt beim nächsten Mal auf
        zahl = _baue(db, cfg)
        db.executemany("INSERT INTO info VALUES(?, ?)", stand.items())
        db.commit()
    except BaseException:
        db.close()
        datei.unlink(missing_ok=True)          # alter Stand bleibt gültig
        raise
    db.close()
    tmp = SPEICHER / "aktuell.tmp"
    tmp.write_text(datei.name, encoding="utf-8")
    os.replace(tmp, SPEICHER / "aktuell")
    for alt in SPEICHER.glob("netz-*.db"):
        if alt.name < datei.name:                # nicht das Netz löschen, das eine andere Session gerade baut
            try:
                alt.unlink()
            except OSError:
                pass                            # wird unter Windows evtl. noch gelesen
    print(f"Gebaut in {time.time() - start:.1f} s: " + ", ".join(f"{k} {v}" for k, v in zahl.items()))


def _baue(db, cfg):
    db.executescript("""
      PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
      CREATE TABLE satz(nr INTEGER PRIMARY KEY, id TEXT UNIQUE, quelle TEXT, klasse TEXT, art TEXT, titel TEXT,
        ort TEXT, erstellt TEXT, zeit TEXT, sort TEXT, anlage TEXT, autor TEXT, projekt TEXT, eltern TEXT, einheit TEXT, felder TEXT, text TEXT);
      CREATE TABLE kante(von TEXT, nach TEXT, art TEXT, basis TEXT, sicher INTEGER, UNIQUE(von, nach, art));
      CREATE TABLE schluessel(wort TEXT PRIMARY KEY, id TEXT);
      CREATE TABLE offen(von TEXT, wort TEXT, UNIQUE(von, wort));
      CREATE TABLE abgelehnt(quelle TEXT, grund TEXT, anzahl INTEGER);
      CREATE TABLE info(name TEXT PRIMARY KEY, wert TEXT);
      CREATE VIRTUAL TABLE fts USING fts5(titel, text, content='satz', content_rowid='nr', tokenize='unicode61 remove_diacritics 2');
      CREATE VIRTUAL TABLE zusammenhang USING fts5(bezug, davor, sammelstelle, tokenize='unicode61 remove_diacritics 2');
    """)
    global GELESEN
    saetze, ablehnung, liegen = {}, Counter(), []
    if GELESEN is None:
        sys.addaudithook(_merke)                 # lässt sich nicht entfernen, merkt aber nur, solange GELESEN gesetzt ist
    GELESEN = set()
    for q in cfg.get("freigabe", []):
        if q not in cfg.get("rohdaten", {}):
            raise Fehler(f"Quelle {q} ist freigegeben, hat aber keinen Pfad unter rohdaten.")
        ordner = (PROJEKT / cfg["rohdaten"][q]).resolve()
        if not ordner.exists():
            raise Fehler(f"Rohdaten für {q} nicht gefunden: {ordner}")
        n = 0
        for s in lade_adapter(q).lies(ordner):
            grund = pruefe_satz(s, q) or ("id doppelt" if s["id"] in saetze else None)
            if grund:
                ablehnung[q, grund] += 1
                continue
            saetze[s["id"]] = s
            n += 1
        if not n:
            raise Fehler(f"Adapter {q} lieferte keinen gültigen Datensatz. Alter Stand bleibt.")
        liegen += ungelesen(q, ordner)
    if liegen:
        db.execute("INSERT INTO info VALUES('ungelesen', ?)", (json.dumps(liegen, ensure_ascii=False),))
        print(f"Nicht gelesen: {len(liegen)} Dateien, z. B. " + ", ".join(liegen[:3]))
    if not saetze:
        raise Fehler("Keine Quelle freigegeben (team.json, freigabe).")
    db.executemany("INSERT INTO abgelehnt VALUES(?,?,?)", [(q, g, n) for (q, g), n in ablehnung.items()])

    kanten, offen, woerter, doppelt = {}, set(), {}, set()

    def kante(von, nach, art, basis, sicher=1):
        if von != nach:
            kanten.setdefault((von, nach, art), (basis, sicher))

    # 1. Schlüssel jedes Datensatzes: eigene Kennung, Alias, Adresse
    for i, s in saetze.items():
        for w in [i.split(":", 1)[1], *s.get("schluessel", [])]:
            w = norm_url(w) if w.startswith("http") else str(w).casefold()
            if woerter.setdefault(w, i) != i:
                doppelt.add(w)
    for w in doppelt:                            # mehrdeutig: lieber keine Verbindung als eine falsche
        woerter.pop(w, None)
    projekte = {k.rsplit("-", 1)[0] for w in woerter for k in [w.upper()] if SCHLUESSEL.fullmatch(k)}

    # 2. Eltern, ausdrückliche Verbindungen, Verweise im Text; Unterteile erben Felder und Projekt
    for i, s in saetze.items():
        if s.get("eltern"):
            if s["eltern"] in saetze:
                kante(i, s["eltern"], "teil_von", "Struktur der Quelle")
            else:
                offen.add((i, s["eltern"]))
        for v in s.get("verbindungen", []):      # [ziel, art]
            z = v[0] if v[0] in saetze else woerter.get(norm_url(v[0]) if v[0].startswith("http") else v[0].casefold())
            kante(i, z, v[1], "Feld der Quelle") if z else offen.add((i, v[0]))
        t = (s.get("titel") or "") + "\n" + s["text"]
        for k in set(SCHLUESSEL.findall(t)):
            z = woerter.get(k.casefold())
            if z:
                kante(i, z, "nennt", k)
            elif k.rsplit("-", 1)[0] in projekte:
                offen.add((i, k))
        for u in set(URL.findall(t)):
            z = woerter.get(norm_url(u))
            if z:
                kante(i, z, "verlinkt", norm_url(u))
        for h in set(SHA.findall(t)):
            z = woerter.get(h) or woerter.get(h[:12]) or woerter.get(h[:7])
            if z and (saetze[z]["id"].split(":", 1)[1].startswith(h) or h.startswith(saetze[z]["id"].split(":", 1)[1])
                      or h in map(str.casefold, saetze[z].get("schluessel", []))):
                kante(i, z, "nennt", h)
    for i, s in saetze.items():
        kette, e = set(), s.get("eltern")
        s["_felder"], s["_projekt"] = dict(s.get("felder") or {}), s.get("projekt") or ""
        while e in saetze and e not in kette:
            kette.add(e)
            for k, v in (saetze[e].get("felder") or {}).items():
                s["_felder"].setdefault(k, v)
            s["_projekt"] = s["_projekt"] or saetze[e].get("projekt") or ""
            e = saetze[e].get("eltern")

    # 3. Personen: Mailadresse verbindet, ein Name allein nur wenn er eindeutig ist
    mails, namen, anzeige = defaultdict(set), Counter(), {}

    def leute(s):
        for rolle, werte in (("verfasst", [s.get("autor")]), ("beteiligt", s.get("beteiligte") or [])):
            for p in werte:
                if p:
                    p = p if isinstance(p, dict) else ({"mail": p} if "@" in p else {"name": p})
                    yield rolle, p.get("name") or "", (p.get("mail") or "").casefold().strip()
    for s in saetze.values():
        for _, name, mail in leute(s):
            if name and mail:
                mails[norm_name(name)].add(mail)
                anzeige.setdefault("person:" + mail, name)
    mehrdeutig = set()
    for i, s in saetze.items():
        s["_autor"] = ""
        for rolle, name, mail in leute(s):
            treffer = mails.get(norm_name(name), set())
            if mail:
                pid, basis = "person:" + mail, mail
            elif len(treffer) == 1:
                pid, basis = "person:" + next(iter(treffer)), f"Name eindeutig: {name}"
            else:
                pid, basis = ("person:?" if treffer else "person:") + norm_name(name), f"nur Name: {name}"
                if treffer:
                    mehrdeutig.add(pid)
            anzeige.setdefault(pid, name or mail)
            kante(i, pid, rolle, basis)
            if rolle == "verfasst":
                s["_autor"] = anzeige[pid]

    # 4. Gespräche: Nachrichten eines Chats gehören zusammen, bis eine längere Pause kommt
    gespraech, fluss = {}, defaultdict(list)
    for i, s in saetze.items():
        if s.get("eltern") in saetze and saetze[s["eltern"]].get("fluss"):
            fluss[s["eltern"]].append((zeitwert(s.get("zeit")), i))
    pause = timedelta(hours=cfg.get("gespraech_pause_stunden", 4))
    # Dazu je Nachricht, worauf sie sich bezieht. Das bleibt vom Text getrennt und ergibt nie eine Verbindung
    umfeld, verlauf = {}, defaultdict(list)      # umfeld: Nachricht -> (antwortet ausdrücklich?, vorherige, nächste zuerst)
    for liste in fluss.values():
        start = letzte = None
        for z, i in sorted(liste):
            antwort = next((v[0] for v in saetze[i].get("verbindungen", []) if v[1] == "antwort_auf" and v[0] in gespraech), None)
            jetzt = datetime.fromisoformat(z) if z else None
            if antwort:
                gespraech[i] = gespraech[antwort]
                umfeld[i] = True, [antwort, *umfeld[antwort][1]][:DAVOR_ZAHL]
                verlauf[gespraech[i]].append((jetzt, i))
                continue
            if start is None or not jetzt or not letzte or jetzt - letzte > pause:
                start = i
            gespraech[i], letzte = start, jetzt
            umfeld[i] = False, [x for t, x in reversed(verlauf[start][-DAVOR_ZAHL:]) if jetzt and t and jetzt - t <= timedelta(minutes=DAVOR_MINUTEN)]
            verlauf[start].append((jetzt, i))

    # 5. Themen: vom Entdecker gefunden, hier per Code geprüft und wörtlich verknüpft
    themen = lade_themen(saetze, gespraech, ablehnung)
    anfang, funde = defaultdict(list), defaultdict(list)
    for tid, th in themen.items():
        for name in th["namen"]:
            w = re.findall(r"\w+", falte(name))
            anfang[w[0]].append((w, tid, name))
            for endung in ("s", "n", "en", "es") if len(w) == 1 else ():
                anfang[w[0] + endung].append(([w[0] + endung], tid, name))
        for b in th["belege"]:
            kante(b["id"], tid, "gehoert_zu", f"Beleg: {b['zitat'][:80]}")
    if anfang:
        for i, s in saetze.items():
            w = re.findall(r"\w+", falte((s.get("titel") or "") + " " + s["text"]))
            for n, x in enumerate(w):
                for muster, tid, name in anfang.get(x, ()):
                    if w[n:n + len(muster)] == muster:
                        funde[tid, name].append(i)
        grenze = max(60, len(saetze) // 50)
        for (tid, name), ids in funde.items():
            if len(set(ids)) > grenze:           # ein Allerweltswort würde alles mit allem verbinden
                ablehnung["thema", f"Name zu allgemein, ignoriert: {name}"] += 1
                themen[tid]["namen"].remove(name)
                continue
            for i in ids:
                kante(i, tid, "gehoert_zu", f"nennt: {name}")
    db.executemany("INSERT INTO abgelehnt VALUES(?,?,?)", [(q, g, n) for (q, g), n in ablehnung.items() if q == "thema"])

    # 6. Ahnungen: Datensätze verschiedener Quellen mit mehreren gemeinsamen seltenen Wörtern
    def einheit(i):
        """Oberster Datensatz unterhalb von Behältern: Ticket, Seite, Meeting, einzelne Nachricht, Commit."""
        gesehen = set()
        while i not in gesehen:
            if i in gespraech:
                return gespraech[i]
            gesehen.add(i)
            e = saetze[i].get("eltern")
            if e not in saetze or saetze[e].get("behaelter"):
                break
            i = e
        return i
    wo = defaultdict(set)
    for i, s in saetze.items():
        if s.get("behaelter"):
            continue
        for w in set(re.findall(r"[^\W\d_]{5,}", falte((s.get("titel") or "") + " " + s["text"]))):
            menge = wo[w]
            if len(menge) <= 8:
                menge.add(einheit(i))
    paare = defaultdict(list)
    for w, ids in wo.items():
        if 2 <= len(ids) <= 8 and w not in STOPP:
            ids = sorted(ids)
            for x in range(len(ids)):
                for y in range(x + 1, len(ids)):
                    if ids[x].split(":")[0] != ids[y].split(":")[0]:
                        paare[ids[x], ids[y]].append(w)
    fest = {frozenset(k[:2]) for k in kanten} | {frozenset((einheit(a), einheit(b))) for a, b, _ in kanten
                                                 if a in saetze and b in saetze}
    je = Counter()
    for (a, b), ws in sorted(paare.items(), key=lambda x: (-len(x[1]), x[0])):
        if len(ws) >= 3 and frozenset((a, b)) not in fest and je[a] < 3 and je[b] < 3:
            je[a] += 1
            je[b] += 1
            kante(a, b, "vermutet", "gemeinsame seltene Wörter: " + ", ".join(sorted(ws)[:6]), 0)

    db.executemany("INSERT INTO satz(id,quelle,klasse,art,titel,text,ort,erstellt,zeit,sort,anlage,autor,projekt,eltern,felder,einheit) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [(i, i.split(":", 1)[0], s["klasse"], s["art"], s.get("titel") or "", s["text"], str(s["ort"]), str(s.get("zeit") or ""),
                     str(s.get("geaendert") or s.get("zeit") or ""), zeitwert(s.get("geaendert") or s.get("zeit")),
                     str(s.get("zeit") or "")[:19].replace(" ", "T"), s["_autor"], s["_projekt"], s.get("eltern") or "", json.dumps(s["_felder"], ensure_ascii=False),
                     "" if s.get("behaelter") else einheit(i))
                    for i, s in saetze.items()]
                   + [(p, "person", "abgeleitet", "person", n, "", "aus allen Quellen", "", "", "", "", "", "", "", "{}", "")
                      for p, n in anzeige.items()]
                   + [(t, "thema", "abgeleitet", th["art"], th["name"], th["worum"] + "\nAuch genannt: " + ", ".join(th["namen"]), "netz/themen.json",
                       "", "", "", "", "", "", "", json.dumps({"namen": th["namen"]}, ensure_ascii=False), "") for t, th in themen.items()])
    db.executemany("INSERT INTO kante VALUES(?,?,?,?,?)", [(*k, *v) for k, v in kanten.items()])
    db.executemany("INSERT OR IGNORE INTO schluessel VALUES(?,?)", woerter.items())
    db.executemany("INSERT INTO offen VALUES(?,?)", offen)
    db.execute("INSERT INTO fts(fts) VALUES('rebuild')")
    wortlaut = lambda ids: "\n".join(((saetze[x].get("titel") or "") + " " + saetze[x]["text"]).strip() for x in ids)
    db.executemany("INSERT INTO zusammenhang(rowid, bezug, davor, sammelstelle) SELECT nr, ?, ?, ? FROM satz WHERE id=?",
                   ((wortlaut(v[:1] if direkt else ()), wortlaut(v[1:] if direkt else v), saetze[saetze[i]["eltern"]].get("titel") or "", i)
                    for i, (direkt, v) in umfeld.items()))
    # Wortschatz der Daten: damit die Suche zusammengesetzte Wörter zerlegen und umgekehrt finden kann
    db.executescript("CREATE VIRTUAL TABLE temp.v USING fts5vocab(main, fts, row); CREATE TABLE wort(w TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID;"
                     "INSERT INTO wort SELECT term, doc FROM temp.v WHERE length(term) BETWEEN 4 AND 60 AND term GLOB '[a-zäöüß]*' AND term NOT GLOB '*[0-9]*'; DROP TABLE temp.v;")
    db.executescript("CREATE INDEX k1 ON kante(von); CREATE INDEX k2 ON kante(nach); CREATE INDEX s1 ON satz(eltern, sort); CREATE INDEX s2 ON satz(einheit);")
    db.executemany("INSERT INTO info VALUES(?,?)", [("gebaut", datetime.now().isoformat(timespec="minutes")),
                                                    ("mehrdeutige_personen", str(len(mehrdeutig)))])
    return {"Datensätze": len(saetze), "Personen": len(anzeige), "Themen": len(themen), "Verbindungen": sum(v[1] for v in kanten.values()),
            "Vermutungen": sum(not v[1] for v in kanten.values()), "offene Verweise": len(offen),
            "abgelehnt": sum(ablehnung.values())}


THEMENARTEN = {"projekt", "initiative", "aufgabe", "verbesserung", "entscheidung", "problem", "thema"}


def lade_themen(saetze, gespraech, ablehnung):
    """Ein Thema gilt nur mit zwei wörtlichen Belegen aus verschiedenen Stellen. Ungeprüftes kommt nicht ins Netz."""
    def stelle(i):
        """Zwei Abschnitte einer Seite oder zwei Sätze eines Meetings sind eine Stelle, nicht zwei."""
        gesehen = set()
        while i not in gespraech and i not in gesehen:
            gesehen.add(i)
            e = saetze[i].get("eltern")
            if e not in saetze or saetze[e].get("behaelter"):
                break
            i = e
        return gespraech.get(i, i)
    p, eng, gut = HIER / "themen.json", lambda s: re.sub(r"\s+", " ", str(s)).strip(), {}
    if not p.exists():
        return gut
    try:
        roh = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise Fehler(f"themen.json ist kein gültiges JSON: {e}")
    for t in roh:
        name = eng(t.get("name", ""))
        tid = "thema:" + re.sub(r"\W+", "-", falte(name)).strip("-")
        namen = list(dict.fromkeys([name, *map(eng, t.get("namen") or [])]))
        namen = [n for n in namen if len(re.sub(r"\W", "", n)) >= 3]
        belege = [b for b in t.get("belege") or [] if b.get("id") in saetze and len(eng(b.get("zitat", ""))) >= 8
                  and eng(b["zitat"]) in eng((saetze[b["id"]].get("titel") or "") + " " + saetze[b["id"]]["text"])]
        grund = None
        if not namen or tid == "thema:" or tid in gut:
            grund = "Name fehlt, ist zu kurz oder doppelt"
        elif t.get("art") not in THEMENARTEN or not eng(t.get("worum", "")):
            grund = "art oder worum fehlt"
        elif len({stelle(b["id"]) for b in belege}) < 2:
            grund = "weniger als zwei wörtliche Belege aus verschiedenen Stellen"
        if grund:
            ablehnung["thema", f"{name or '?'}: {grund}"] += 1
            continue
        gut[tid] = {"name": name, "art": t["art"], "worum": eng(t["worum"]), "namen": namen, "belege": belege}
    return gut


# ---------- Abfragen ----------
def oeffne_db():
    z = SPEICHER / "aktuell"
    if not z.exists():
        raise Fehler("Noch kein Netz gebaut. Zuerst: netz.py baue")
    db = sqlite3.connect((SPEICHER / z.read_text(encoding="utf-8").strip()).as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def finde_id(db, i):
    if db.execute("SELECT 1 FROM satz WHERE id=?", (i,)).fetchone():
        return i
    r = db.execute("SELECT id FROM schluessel WHERE wort=?", (norm_url(i) if i.startswith("http") else i.casefold(),)).fetchone()
    if not r:
        raise Fehler(f"Unbekannte ID: {i}")
    return r["id"]


def synonyme():
    p = HIER / "synonyme.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {falte(k): [falte(x) for x in v] for k, v in d.items()}


def zerlegt(db, f):
    """Zusammengesetzte Wörter: Freigabeprozess findet auch "Prozess zur Freigabe", Zertifikate auch Gerätezertifikat."""
    if len(f) < 5 or not f.isalpha():
        return []
    def stamm(w):                                 # Erneuerung und Erneuern, Verteilung und Verteilserver
        kurz = re.sub(r"(ungen|ung|en|er|es|e|n|s)$", "", w)
        return kurz if len(kurz) >= 4 else w
    anfang = lambda s: db.execute("SELECT sum(n) FROM wort WHERE w >= ? AND w < ? AND length(w) <= ?", (s, s + "\uffff", len(s) + 4)).fetchone()[0] or 0
    aus, bestes, halb = [], 0, []
    for i in range(4, len(f) - 3) if len(f) >= 9 else ():
        rechts = f[i:]
        for links in {f[:i], f[:i - 2] if f[i - 2:i] in ("es", "en") else f[:i - 1] if f[i - 1] in "sn" else f[:i]}:
            if len(links) < 4 or len(stamm(rechts)) < 4:
                continue
            l_, r_ = anfang(links), anfang(stamm(rechts))
            wert = min(l_, r_)
            halb += [(len(x), x) for x, y in ((links, l_), (stamm(rechts), r_)) if y and len(x) >= 6]
            if wert and (len(links) * len(rechts), wert) > (bestes, 0):
                aus, bestes = [(links, stamm(rechts))], len(links) * len(rechts)
    if halb and not (aus and db.execute("SELECT 1 FROM fts WHERE fts MATCH ? LIMIT 1", (fts_wort(aus[0]),)).fetchone()):
        aus = [(max(halb)[1],)]                    # beide Teile zusammen gibt es nirgends: wenigstens der längere bekannte
    # ... und Wörter der Daten, in denen das gesuchte Wort hinten steckt
    aus += [z[0] for z in db.execute("SELECT w FROM wort WHERE w LIKE ? AND w NOT LIKE ? ORDER BY n DESC LIMIT 12", (f"%{stamm(f)}%", f"{stamm(f)}%"))
            if len(z[0]) - z[0].rfind(stamm(f)) <= len(f) + 2]
    return aus


def steckt(f, t):
    if isinstance(f, tuple):
        return all(x in t for x in f)
    return (f[:-2] if len(f) >= 8 else f) in t


def begriffe(text, themen=(), db=None):
    """Jeder Begriff ist eine Liste gleichwertiger Formen. Nennt die Frage ein Thema, zählen auch dessen andere Namen.
    Mit db kommen zerlegte Wörter dazu, nur zum Suchen: Gezählt wird immer das genannte Wort."""
    syn, aus = synonyme(), []
    for namen in themen:
        text = re.sub(r"\b" + re.escape(namen[0]) + r"\b", " ", text, flags=re.I)
        aus.append([falte(n) for n in namen])
    for w in re.findall(r"\w+(?:-\w+)*", text):
        f = falte(w)
        if f not in STOPP and w.casefold() not in STOPP and (len(f) > 1 or f.isdigit()):
            aus.append([f, *syn.get(f, []), *(zerlegt(db, f) if db else [])])
    return aus


def fts_wort(f):
    if isinstance(f, tuple):
        return "(" + " AND ".join(f'"{x}"*' for x in f) + ")"
    stamm = f[:-2] if len(f) >= 8 else f[:-1] if len(f) >= 6 else f    # Beugung grob abfangen
    return '"' + f.replace('"', "") + '"' if re.search(r"[\d-]", f) or len(f) < 4 else f'"{stamm}"*'


def filter_sql(a):
    w, p = ["s.quelle<>'person'"], []
    for spalte in ("quelle", "art"):
        if getattr(a, spalte):
            w.append(f"s.{spalte}=?")
            p.append(getattr(a, spalte))
    if a.projekt:
        w.append("s.projekt=? COLLATE NOCASE")
        p.append(a.projekt)
    if a.autor:
        w.append("s.id IN (SELECT von FROM kante WHERE art='verfasst' AND nach IN "
                 "(SELECT id FROM satz WHERE quelle='person' AND (titel=? COLLATE NOCASE OR id=?)))")
        p += [a.autor, "person:" + a.autor.casefold()]
    if a.von:
        w.append("s.sort>=?")
        p.append(zeitwert(a.von))
    if a.bis:
        w.append("s.sort<>'' AND s.sort<=?")
        p.append(zeitwert(a.bis) if "T" in a.bis else a.bis + "T23:59:59")
    for name, op in (("angelegt_von", ">="), ("angelegt_bis", "<=")):
        w_ = getattr(a, name, None)
        if w_:
            w.append(f"s.anlage<>'' AND s.anlage{op}?")
            p.append(w_ if "T" in w_ else w_ + ("" if op == ">=" else "T23:59:59"))
    for f in a.feld or []:
        if "=" not in f:
            raise Fehler("--feld braucht NAME=WERT")
        k, v = f.split("=", 1)
        w.append("EXISTS(SELECT 1 FROM json_each(s.felder) j LEFT JOIN json_each(CASE WHEN j.type='array' THEN j.value ELSE json_array(j.value) END) e "
                 "WHERE j.key=? AND CAST(e.value AS TEXT)=? COLLATE NOCASE)")
        p += [k, v]
    if a.text:
        fts = " AND ".join("(" + " OR ".join(map(fts_wort, g)) + ")" for g in begriffe(a.text))
        if not fts:
            raise Fehler("--text enthält kein suchbares Wort")
        w.append("s.nr IN (SELECT rowid FROM fts WHERE fts MATCH ?)")
        p.append(fts)
    return " AND ".join(w), p


def themen_in(db, text):
    """Themen, deren Name im Text vorkommt: {id: [genannter Name, übrige Namen]}"""
    t, aus = " " + " ".join(re.findall(r"\w+", falte(text))) + " ", {}
    for z in db.execute("SELECT id, felder FROM satz WHERE quelle='thema'"):
        namen = json.loads(z["felder"])["namen"]
        for n in namen:
            if " " + " ".join(re.findall(r"\w+", falte(n))) + " " in t:
                aus[z["id"]] = [n] + [x for x in namen if x != n]
                break
    return aus


def suche(db, a):
    gemeint = themen_in(db, a.anfrage)
    gruppen = begriffe(a.anfrage, gemeint.values(), db)
    if not gruppen:
        raise Fehler("Die Suche enthält kein suchbares Wort.")
    wo, p = filter_sql(a)
    fts = " OR ".join(fts_wort(f) for g in gruppen for f in g)
    basis = "FROM fts JOIN satz s ON s.nr=fts.rowid WHERE fts MATCH ? AND " + wo
    # Alle Treffer schlank holen und je Quelle auswählen: die besten und, bei Fragen zum Stand, die neuesten.
    # Ein globaler Schnitt würde kleine Quellen wie Chats hinter Tausenden Commits abschneiden.
    alle = db.execute("SELECT s.nr, s.quelle, s.sort, bm25(fts, 3.0, 1.0) AS b " + basis, (fts, *p)).fetchall()
    gesamt, je_quelle, wahl = len(alle), defaultdict(list), {}
    for z in alle:
        je_quelle[z["quelle"]].append(z)
    # Zweite Rangfolge mit den genauen Wörtern: Gekürzte Wortstämme finden mehr, machen seltene Wörter aber beliebig
    # Sie zählt nur, was wirklich gefragt wurde, nicht die Zerlegungen: "stack" soll nicht wegen "haystack" oben stehen
    genau = " OR ".join(dict.fromkeys(f'"{w}"' for g in gruppen for w in re.findall(r"\w+", g[0])))
    exakt = dict(db.execute("SELECT s.nr, bm25(fts, 3.0, 1.0) " + basis, (genau, *p)).fetchall()) if genau else {}
    streng = set()
    if a.stand and len(gruppen) > 1:
        und = " AND ".join("(" + " OR ".join(map(fts_wort, g)) + ")" for g in gruppen)
        streng = {z[0] for z in db.execute("SELECT rowid FROM fts WHERE fts MATCH ?", (und,))}
    for liste in je_quelle.values():
        for z in heapq.nsmallest(150, liste, key=lambda z: z["b"]):
            wahl[z["nr"]] = z["b"]
        for z in heapq.nsmallest(150, (z for z in liste if z["nr"] in exakt), key=lambda z: exakt[z["nr"]]):
            wahl[z["nr"]] = z["b"]
        if a.stand:
            for z in heapq.nlargest(100, [z for z in liste if not streng or z["nr"] in streng], key=lambda z: z["sort"]):
                wahl[z["nr"]] = z["b"]
    # Dazu Nachrichten, bei denen ein Begriff nur im Zusammenhang steht: erst die mit den meisten Begriffen, dann beste oder neueste.
    # Der Name der Sammelstelle allein reicht nicht, sonst träfe das Kanalthema alles darin
    eigene, eigen_b = set(wahl), {z["nr"]: z["b"] for z in alle}
    neben = db.execute(f"SELECT s.nr, s.quelle, s.sort, bm25(zusammenhang, {', '.join(map(str, ZUSAMMENHANG.values()))}) AS b "
                       "FROM zusammenhang JOIN satz s ON s.nr=zusammenhang.rowid WHERE zusammenhang MATCH ? AND " + wo, (f"{{bezug davor}} : ({fts})", *p)).fetchall()
    nah, deckt, hilft, je_quelle = {z["nr"]: z["b"] for z in neben}, Counter(), set(), defaultdict(list)
    haeufig = []
    for g in gruppen:
        wort = " OR ".join(map(fts_wort, g))
        schon = {z[0] for z in db.execute("SELECT rowid FROM fts WHERE fts MATCH ?", (wort,))} if len(gruppen) > 1 else set(eigen_b)
        haeufig.append(db.execute("SELECT count(*) FROM fts WHERE fts MATCH ?", (fts_wort(g[0]),)).fetchone()[0])
        for feld, gewicht in ZUSAMMENHANG.items():   # vom stärksten zum schwächsten, jeder Begriff zählt einmal
            dazu = {z[0] for z in db.execute("SELECT rowid FROM zusammenhang WHERE zusammenhang MATCH ?", (f"{feld} : ({wort})",))} - schon
            for nr in dazu:
                deckt[nr] += gewicht
            schon |= dazu
            hilft |= dazu
    # Seltene Wörter sagen mehr als häufige: "Zertifikat" wiegt mehr als "Problem"
    menge = db.execute("SELECT count(*) FROM satz").fetchone()[0]
    gewichte = [math.log(1 + menge / max(1, n)) for n in haeufig]
    for z in {z["nr"]: z for z in (*alle, *neben) if z["nr"] in hilft}.values():
        b = eigen_b.get(z["nr"], 0) + nah.get(z["nr"], 0)
        je_quelle[z["quelle"]].append((round(deckt[z["nr"]], 1), z["sort"] if a.stand else -b, z["nr"]))
    for liste in je_quelle.values():
        for _, _, nr in heapq.nlargest(50, liste):
            wahl[nr] = eigen_b.get(nr, 0)
    nummern, zeilen, umfeld = list(wahl), [], {}
    for i in range(0, len(nummern), 500):
        teil = nummern[i:i + 500]
        zeilen += db.execute(f"SELECT * FROM satz WHERE nr IN ({','.join('?' * len(teil))})", teil).fetchall()
        umfeld.update((z["rowid"], z) for z in db.execute(f"SELECT rowid, * FROM zusammenhang WHERE rowid IN ({','.join('?' * len(teil))})", teil))
    genauestes = min(exakt.values(), default=-1) or -1
    bestes = min(wahl.values(), default=-1) or -1      # bm25 ist negativ, kleiner ist besser
    # Termine und falsche Daten in der Zukunft sollen nicht bestimmen, was als neu gilt
    neu = min(max((z["sort"] for z in zeilen if z["sort"] and (z["nr"] in eigene or not eigene)), default=""), datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds"))

    def frische(z):
        if not a.stand or not neu:
            return 1.0
        if not z["sort"]:
            return 0.3
        tage = max(0, (datetime.fromisoformat(neu) - datetime.fromisoformat(z["sort"])).days)
        return 0.3 + 0.7 * 0.5 ** (tage / 60)
    satz, punkte, grund, deckung, meiste = {}, {}, {}, {}, Counter()
    for z in zeilen:
        t = falte(z["titel"] + " " + z["text"])
        fehlt = [n for n, g in enumerate(gruppen) if not any(steckt(f, t) for f in g)]
        treffer = len(gruppen) - len(fehlt)
        # Wörtlich genannte Begriffe zählen voll, nur über Zerlegung oder Synonym gefundene halb
        eigen = sum(w * (1 if steckt(g[0], t) else 0.5) for n, (g, w) in enumerate(zip(gruppen, gewichte)) if n not in fehlt) / sum(gewichte)
        wert, dazu = 0.45 * eigen + 0.9 * exakt.get(z["nr"], 0) / genauestes, 0
        if fehlt and z["nr"] in umfeld:
            rundum = [(falte(umfeld[z["nr"]][k]), gewicht) for k, gewicht in ZUSAMMENHANG.items()]
            mehr = [max((gewicht for t, gewicht in rundum if any(steckt(f, t) for f in gruppen[n])), default=0) for n in fehlt]
            dazu = sum(m > 0 for m in mehr)
            zusatz = sum(m * gewichte[n] for m, n in zip(mehr, fehlt)) / sum(gewichte)
            voll = sum(gewichte[n] for m, n in zip(mehr, fehlt) if m) / sum(gewichte)
            # Gedeckelt: Gleich viele Begriffe im eigenen Text wiegen immer mehr
            wert = max(wert, min(1.35 * (eigen + voll), wert + 1.35 * zusatz + 0.2 * min(1, nah.get(z["nr"], 0) / bestes))) if dazu else wert
            if dazu:
                deckung[z["id"]] = treffer + dazu
        meiste[z["quelle"]] = max(meiste[z["quelle"]], treffer)
        satz[z["id"]] = z
        punkte[z["id"]] = wert * frische(z)
        grund[z["id"]] = f"{treffer}/{len(gruppen)} Begriffe" + (f", {dazu} im Zusammenhang" if dazu else "")
    for tid in gemeint:                          # was zum gefragten Thema gehört, zählt mehr
        for k in db.execute("SELECT von FROM kante WHERE nach=? AND art='gehoert_zu'", (tid,)):
            if k["von"] in punkte:
                punkte[k["von"]] += 0.3
    # Aktivierung breitet sich aus: Nachbarn guter Treffer werden mitgefunden
    beste = sorted(punkte, key=lambda i: -punkte[i])[:15]
    for i in beste:
        for k in db.execute("SELECT nach AS n, art, sicher FROM kante WHERE von=? UNION ALL SELECT von, art, sicher FROM kante WHERE nach=? LIMIT 60", (i, i)).fetchall():
            grad = db.execute("SELECT count(*) FROM (SELECT 1 FROM kante WHERE nach=? OR von=? LIMIT 200)", (k["n"], k["n"])).fetchone()[0]
            plus = punkte[i] * (0.4 if k["sicher"] else 0.12) / math.sqrt(max(1, grad))
            if k["n"] in punkte:
                punkte[k["n"]] += plus * 0.3
                continue
            z = db.execute(f"SELECT s.* FROM satz s WHERE s.id=? AND {wo}", (k["n"], *p)).fetchone()
            if z:
                satz[k["n"]], punkte[k["n"]] = z, plus * frische(z)
                grund[k["n"]] = f"verbunden mit {i} ({k['art']})"
    # Plätze je Quelle begrenzen, damit große Quellen kleine nicht verdrängen
    # und jeder Quelle mit gutem Treffer einen Platz sichern
    reihe, je, je_einheit = sorted(punkte, key=lambda i: (-punkte[i], i)), Counter(), Counter()
    aus = []
    for i in reihe:
        if not je[satz[i]["quelle"]] and punkte[i] >= 0.5 * punkte[reihe[0]] and len(aus) < a.limit:
            je[satz[i]["quelle"]] += 1
            je_einheit[satz[i]["einheit"] or i] += 1
            aus.append(i)
    # Eine Antwort nennt selten das Wort aus der Frage. Ein Viertel der Plätze bekommen deshalb die besten Treffer mit Zusammenhang,
    # wenn sie so viele Begriffe abdecken wie der beste eigene Treffer ihrer Quelle und mindestens die Hälfte der Anfrage
    for i in [i for i in reihe if deckung.get(i, 0) >= max(meiste[satz[i]["quelle"]], len(gruppen) / 2)][:a.limit // 4]:
        if i not in aus and len(aus) < a.limit:
            je[satz[i]["quelle"]] += 1             # zählt nicht zu den drei je Gespräch, sonst fehlt die Frage selbst
            aus.append(i)
    # Erst höchstens drei Stücke je Seite, Ticket oder Gespräch. Bleibt Platz, wird aufgefüllt
    for grenze, stuecke in ((math.ceil(a.limit / 2), 3), (a.limit, 3), (a.limit, a.limit)):
        for i in reihe:
            e = satz[i]["einheit"] or i
            if len(aus) < a.limit and i not in aus and je[satz[i]["quelle"]] < grenze and je_einheit[e] < stuecke:
                je[satz[i]["quelle"]] += 1
                je_einheit[e] += 1
                aus.append(i)
    aus.sort(key=lambda i: (-punkte[i], i))
    ausgabe(f"{gesamt} Datensätze enthalten mindestens einen Begriff. Gezeigt: {len(aus)}, auch verbundene ohne eigenen Treffer"
            + ("" if any(punkte[i] and grund[i].startswith(f"{len(gruppen)}/") for i in aus) or len(gruppen) < 3 else ". Kein Treffer enthält alle Begriffe: kürzer oder anders formulieren"))
    for i in aus:
        z = satz[i]
        t = re.sub(r"\s+", " ", z["text"])
        ft, pos = falte(t), 0
        for g in gruppen:
            q = ft.find(g[0][:-2] if len(g[0]) >= 8 else g[0])
            if q >= 0:
                pos = max(0, q - 60)
                break
        ausgabe(f"\n{i}  [{z['klasse']}, {z['art']}, {z['zeit'] or 'ohne Datum'}, {z['autor'] or '-'}]  {grund[i]}{'  WEGWEISER, kein Beleg: weiter mit thema' if z['quelle'] == 'thema' else ''}\n  {z['titel']}\n  … {t[pos:pos + 220]}")
    if not aus and any((a.quelle, a.art, a.projekt, a.feld)):
        ausgabe(hinweis_null(db, a))
    protokoll({"befehl": "suche", "anfrage": a.anfrage, "filter": "".join(f" --{k} {v}" for k, v in vars(a).items() if v and k not in ("befehl", "anfrage", "limit")), "treffer": gesamt, "ids": aus})


def hinweis_null(db, a):
    """Eine 0 kann heißen: gibt es nicht. Oder: Filter falsch geschrieben. Deshalb zeigen, was es gibt."""
    aus = ["Null Treffer. Vor der Antwort prüfen, ob die Filter stimmen:"]
    for s in ("quelle", "art"):
        aus.append(f"  {s}: " + ", ".join(z[0] for z in db.execute(f"SELECT {s} FROM satz WHERE quelle NOT IN ('person','thema') GROUP BY {s} ORDER BY count(*) DESC LIMIT 25")))
    wo, p = ("WHERE quelle=?", [a.quelle]) if a.quelle else ("", [])
    aus.append("  feld: " + ", ".join(z[0] for z in db.execute(f"SELECT j.key FROM (SELECT felder FROM satz {wo} ORDER BY random() LIMIT 3000) s, json_each(s.felder) j GROUP BY j.key LIMIT 40", p)))
    for f in a.feld or []:
        k = f.split("=", 1)[0]
        werte = [str(z[0]) for z in db.execute("SELECT j.value FROM satz s, json_each(s.felder) j WHERE j.key=? AND j.type<>'array' GROUP BY j.value ORDER BY count(*) DESC LIMIT 15", (k,))]
        if werte:
            aus.append(f"  Werte von {k}: " + ", ".join(werte))
    return "\n".join(aus)


def zaehle(db, a):
    wo, p = filter_sql(a)
    if a.quelle != "thema":
        wo += " AND s.quelle<>'thema'"
    n = db.execute(f"SELECT count(*) FROM satz s WHERE {wo}", p).fetchone()[0]
    filt = {k: v for k, v in vars(a).items() if v and k not in ("befehl", "limit")}
    kennung = "zaehlung:" + hashlib.sha256(json.dumps([filt, n], sort_keys=True).encode()).hexdigest()[:10]
    zeilen = [f"Anzahl: {n}"]
    if a.gruppe:
        c = Counter()
        for z in db.execute(f"SELECT s.* FROM satz s WHERE {wo}", p):
            w = z[a.gruppe] if a.gruppe in ("quelle", "art", "projekt", "autor", "klasse") else \
                z["sort"][:7] if a.gruppe == "monat" else z["anlage"][:7] if a.gruppe == "angelegt" else json.loads(z["felder"]).get(a.gruppe)
            for x in w if isinstance(w, list) else [w]:
                c[str(x) if x not in (None, "") else "(leer)"] += 1
        zeilen += [f"{k}: {v}" for k, v in c.most_common(100)]
    if not a.art and n:                          # Kommentare erben die Felder ihres Tickets: sonst zählt man sie versehentlich mit
        arten = db.execute(f"SELECT s.art, count(*) c FROM satz s WHERE {wo} GROUP BY s.art ORDER BY c DESC", p).fetchall()
        if len(arten) > 1:
            zeilen.append("Achtung, verschiedene Arten: " + ", ".join(f"{z['art']} {z['c']}" for z in arten) + ". Mit --art eingrenzen.")
    text = "\n".join(zeilen)                     # nur Ergebnisse, keine IDs: sonst "belegt" eine ID zufällig eine Zahl
    beispiele = "".join("\n  " + z["id"] for z in db.execute(f"SELECT s.id FROM satz s WHERE {wo} ORDER BY s.sort DESC LIMIT 20", p))
    ausgabe(f"{kennung}\nFilter: {json.dumps(filt, ensure_ascii=False)}\n{text}{beispiele}" + ("\n  …" if n > 20 else ""))
    if not n:
        ausgabe(hinweis_null(db, a))
    elif a.von or a.bis:
        ausgabe("Hinweis: --von/--bis meint die letzte Änderung. Für \"angelegt\" oder \"erstellt\" gibt es --angelegt-von und --angelegt-bis.")
    protokoll({"befehl": "zaehle", "id": kennung, "filter": filt, "text": text})


def teile(db, i):
    aus, stapel = [], [i]
    while stapel:
        x = stapel.pop()
        aus.append(x)
        stapel += [z["id"] for z in db.execute("SELECT id FROM satz WHERE eltern=? ORDER BY nr DESC", (x,))]
    return aus


def oeffne(db, a):
    i = finde_id(db, a.id)
    ids = teile(db, i)
    gelesen, platz, pos = [], SEITE, 0
    alle = ids if a.teile else ids[:1]
    if a.gespraech:
        e = db.execute("SELECT einheit FROM satz WHERE id=?", (i,)).fetchone()[0]
        alle = [z["id"] for z in db.execute("SELECT id FROM satz WHERE einheit=? AND einheit<>'' ORDER BY sort, nr", (e,))] or alle
    elif a.umfeld:
        s = db.execute("SELECT eltern, sort, nr FROM satz WHERE id=?", (i,)).fetchone()
        if not s["eltern"]:
            raise Fehler("Ohne übergeordneten Datensatz gibt es kein Umfeld.")
        q = "SELECT id FROM satz WHERE eltern=? AND (sort, nr) {} (?, ?) ORDER BY sort {}, nr {} LIMIT ?"
        w = (s["eltern"], s["sort"], s["nr"], min(a.umfeld, 30))
        alle = [z["id"] for z in db.execute(q.format("<", "DESC", "DESC"), w)][::-1] + [i] \
            + [z["id"] for z in db.execute(q.format(">", "ASC", "ASC"), w)]
    for x in alle:
        z = db.execute("SELECT * FROM satz WHERE id=?", (x,)).fetchone()
        ende = pos + max(1, len(z["text"]))
        if ende > a.ab and platz > 0:
            v = max(0, a.ab - pos)
            stueck = z["text"][v:v + platz]
            if v == 0:
                ausgabe(f"=== {x}  [{z['klasse']}, {z['art']}, erstellt {z['erstellt'] or '?'}, Stand {z['zeit'] or '?'}, {z['autor'] or '-'}, Projekt {z['projekt'] or '-'}]"
                        f"\nTitel: {z['titel']}\nFelder: {z['felder']}\nFundstelle: {z['ort']}")
            ausgabe(stueck)
            gelesen.append([x, v, v + len(stueck)])
            platz -= max(1, len(stueck))
        pos = ende
    naechste = a.ab + SEITE - platz
    if naechste < pos:
        ausgabe(f"\n>>> Noch nicht alles gelesen. Weiter mit: oeffne {i} {'--teile ' if a.teile else '--gespraech ' if a.gespraech else f'--umfeld {a.umfeld} ' if a.umfeld else ''}--ab {naechste}")
    if not a.teile and not a.umfeld and not a.gespraech and len(ids) > 1:
        ausgabe(f"\n>>> Hat {len(ids) - 1} Unterteile. Alles lesen mit: oeffne {i} --teile")
    protokoll({"befehl": "oeffne", "id": i, "gelesen": gelesen})


def verbinde(db, a):
    i = finde_id(db, a.id)
    gesehen, rand, funde = {i}, [i], []
    for stufe in range(1, a.tiefe + 1):
        neu = []
        for x in rand:
            if stufe > 1 and x.startswith(("person:", "thema:")):
                continue                       # Personen sind Knotenpunkte, darüber hinaus wird alles beliebig
            for k in db.execute("""SELECT k.nach AS n, k.art, k.basis, k.sicher, '->' AS r FROM kante k WHERE k.von=?
                                   UNION ALL SELECT k.von, k.art, k.basis, k.sicher, '<-' FROM kante k WHERE k.nach=?""", (x, x)):
                if k["n"] not in gesehen:
                    gesehen.add(k["n"])
                    neu.append(k["n"])
                    z = db.execute("SELECT * FROM satz WHERE id=?", (k["n"],)).fetchone()
                    funde.append((stufe, -k["sicher"], z["sort"], x, k, z))
        rand = neu
    funde.sort(key=lambda f: f[2], reverse=True)
    funde.sort(key=lambda f: f[:2])
    ausgabe(f"{len(funde)} Verbindungen von {i}, gezeigt: {min(len(funde), a.limit)}")
    for s, _, _, x, k, z in funde[:a.limit]:
        ausgabe(f"{'  ' * (s - 1)}{x} {k['r']} {k['art']}{'' if k['sicher'] else ' (NUR VERMUTET)'} {z['id']}  [{z['zeit'] or '-'}] {z['titel'][:90]}  | {k['basis']}")
    protokoll({"befehl": "verbinde", "id": i, "anzahl": len(funde), "ids": [f[5]["id"] for f in funde[:a.limit]]})


def themen(db, a):
    zeilen = db.execute("""SELECT t.id, t.art, t.titel, t.text, count(s.id) n, count(DISTINCT s.quelle) q, min(nullif(s.sort,'')) von, max(s.sort) bis,
        group_concat(DISTINCT s.quelle) quellen FROM satz t LEFT JOIN kante k ON k.nach=t.id AND k.art='gehoert_zu' LEFT JOIN satz s ON s.id=k.von
        WHERE t.quelle='thema' GROUP BY t.id ORDER BY bis DESC""").fetchall()
    ausgabe(f"{len(zeilen)} Themen, zuletzt aktive zuerst")
    for z in zeilen:
        ausgabe(f"\n{z['id']}  [{z['art']}] {z['titel']}: {z['n']} Stellen in {z['quellen']}, {(z['von'] or '?')[:10]} bis {(z['bis'] or '?')[:10]}\n  {z['text'].splitlines()[0]}")
    protokoll({"befehl": "themen", "anzahl": len(zeilen)})


def thema(db, a):
    treffer = [a.name] if db.execute("SELECT 1 FROM satz WHERE id=? AND quelle='thema'", (a.name,)).fetchone() else list(themen_in(db, a.name))
    if not treffer:
        raise Fehler("Kein Thema mit diesem Namen. Alle zeigt: themen")
    gezeigt = []
    for tid in treffer:
        t = db.execute("SELECT * FROM satz WHERE id=?", (tid,)).fetchone()
        z = db.execute("""SELECT s.*, k.basis FROM kante k JOIN satz s ON s.id=k.von WHERE k.nach=? AND k.art='gehoert_zu' ORDER BY s.sort DESC""", (tid,)).fetchall()
        ausgabe(f"{tid}  [{t['art']}] {t['titel']}\n{t['text']}\nWEGWEISER, kein Beleg: Für Belege die Stellen öffnen.\n"
                f"Quellen: {dict(Counter(x['quelle'] for x in z))}\nBeteiligt: {', '.join(n for n, _ in Counter(x['autor'] for x in z if x['autor']).most_common(8))}\n"
                f"Verlauf, Neuestes zuerst, gezeigt {min(len(z), a.limit)} von {len(z)}:")
        gezeigt += [x["id"] for x in z[:a.limit]]
        for x in z[:a.limit]:
            ausgabe(f"- {x['zeit'][:10] or 'ohne Datum'}  {x['id']}  {x['autor'] or '-'}: {re.sub(chr(10), ' ', x['text'] or x['titel'])[:140]}")
    protokoll({"befehl": "thema", "ids": treffer + gezeigt})


# ---------- Entdecken ----------
def lage(db):
    """Je Einheit: fest verbunden, über Thema verbunden, vermutet, nur Person."""
    einheit = {z["id"]: z["einheit"] for z in db.execute("SELECT id, einheit FROM satz WHERE einheit<>''")}
    art, themen_von, ueber = defaultdict(set), defaultdict(set), 0
    for z in db.execute("SELECT von, nach, art, sicher FROM kante WHERE art NOT IN ('teil_von', 'unterseite_von')"):
        a, b = einheit.get(z["von"]), einheit.get(z["nach"])
        if a and z["nach"].startswith("person:"):
            art["person"].add(a)
        elif a and z["art"] == "gehoert_zu":
            themen_von[z["nach"]].add(a)
        elif a and b and a != b:
            art["fest" if z["sicher"] else "vermutet"].update((a, b))
            ueber += z["sicher"] and a.split(":")[0] != b.split(":")[0]
    for es in themen_von.values():
        if len(es) > 1:                         # ein Thema mit nur einer Stelle verbindet nichts
            art["thema"] |= es
    return einheit, art, ueber


def sichtstand():
    p = PROJEKT / "wissen" / "gesichtet.json"
    return p, (json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})


def einheit_text(db, e):
    # Gespräche nach Zeit, Seiten und Meetings in Lesereihenfolge
    kopf = db.execute("SELECT eltern FROM satz WHERE id=?", (e,)).fetchone()[0]
    gespraech = kopf and db.execute("SELECT 1 FROM satz WHERE einheit=? AND id<>einheit AND eltern=?", (e, kopf)).fetchone()
    return "\n".join(f"[{z['id']} | {z['zeit'][:16]} | {z['autor'] or '-'}] {z['titel']}\n{z['text']}" for z in
                     db.execute("SELECT * FROM satz WHERE einheit=? ORDER BY " + ("sort, nr" if gespraech else "nr"), (e,)))


def rest_ab(stand, e, text):
    """Ab welchem Zeichen ist die Einheit noch ungelesen? Gewachsene Gespräche werden nur ergänzt."""
    s = stand.get(e)
    if s and hashlib.sha256(text[:s[0]].encode()).hexdigest()[:12] == s[1]:
        return s[0]
    return 0


def sichte(db, a):
    aus = set(config().get("nicht_sichten", []))
    einheit, art, _ = lage(db)
    p, stand = sichtstand()
    kopf = {z["id"]: z for z in db.execute("SELECT id, quelle, klasse, sort FROM satz WHERE id=einheit")}
    juengste = {z[0]: z[1] for z in db.execute("SELECT einheit, max(sort) FROM satz WHERE einheit<>'' GROUP BY einheit")}
    kand = [e for e in set(einheit.values()) if e in kopf and kopf[e]["quelle"] not in aus and (not a.quelle or kopf[e]["quelle"] == a.quelle)]
    # Reihum durch die Quellen, damit keine große Quelle die anderen verdrängt. Je Quelle: Unverbundenes und Neues zuerst
    kand.sort(key=lambda e: juengste[e], reverse=True)
    kand.sort(key=lambda e: (e in art["fest"]) + (e in art["thema"]))
    je, rang = Counter(), {}
    for e in kand:
        rang[e] = je[kopf[e]["quelle"]]
        je[kopf[e]["quelle"]] += 1
    platz, gezeigt = a.zeichen, 0
    for e in sorted(kand, key=lambda e: (rang[e], e)):
        if platz < 400:
            break
        text = einheit_text(db, e)
        ab = rest_ab(stand, e, text)
        if ab >= len(text):
            continue
        teil = text[ab:ab + platz]
        ausgabe(f"##### Einheit {e}" + (f" (Fortsetzung ab Zeichen {ab})" if ab else "") + f"\n{teil}\n")
        ende = ab + len(teil)
        stand[e] = [ende, hashlib.sha256(text[:ende].encode()).hexdigest()[:12]]
        platz -= len(teil)
        gezeigt += 1
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(stand), encoding="utf-8")
    ausgabe(f">>> {gezeigt} Einheiten gezeigt und als gesichtet vermerkt." if gezeigt else ">>> Alles gesichtet.")


def entdecke(db, a):
    """Begriffe, die in mehreren Einheiten und bei mehreren Leuten auftauchen, aber noch zu keinem Thema gehören."""
    aus, (einheit, art, _) = set(config().get("nicht_sichten", [])), lage(db)
    bekannt = {w for z in db.execute("SELECT felder FROM satz WHERE quelle='thema'") for n in json.loads(z["felder"])["namen"] for w in re.findall(r"\w+", falte(n))}
    orte, leute, form = defaultdict(set), defaultdict(set), {}
    for z in db.execute("SELECT id, quelle, einheit, titel, text, autor FROM satz WHERE einheit<>''"):
        if z["quelle"] in aus or z["einheit"] in art["thema"]:
            continue
        for w in set(re.findall(r"\b[A-ZÄÖÜ][\w-]{3,}\b", z["titel"] + " " + z["text"])):
            f_ = falte(w)
            if f_ not in STOPP and f_ not in bekannt and not SCHLUESSEL.fullmatch(w):
                orte[f_].add(z["einheit"])
                leute[f_].add(z["autor"])
                form.setdefault(f_, w)
    grenze = max(25, len(set(einheit.values())) // 200)
    gut = [w for w, o in orte.items() if 3 <= len(o) <= grenze and len(leute[w]) >= 2]
    gut.sort(key=lambda w: (-len({e.split(':')[0] for e in orte[w]}), -len(orte[w]), w))
    gruppen = []
    for w in gut[:400]:                          # Begriffe, die meist zusammen auftreten, gehören zusammen
        for g in gruppen:
            if len(orte[w] & g[1]) / len(orte[w] | g[1]) >= 0.4:
                g[0].append(w)
                break
        else:
            gruppen.append(([w], orte[w]))
    ausgabe(f"{len(gruppen)} auffällige Begriffe oder Gruppen, gezeigt {min(len(gruppen), a.limit)}. Das sind Hinweise, noch keine Themen.")
    for ws, o in gruppen[:a.limit]:
        ausgabe(f"- {', '.join(form[w] for w in ws[:6])}: {len(o)} Einheiten in {', '.join(sorted({e.split(':')[0] for e in o}))}, z. B. {', '.join(sorted(o)[:3])}")


def zustand(db, _=None):
    q = lambda s, *p: db.execute(s, p).fetchall()
    # Gezählt werden Einheiten (Gespräch, Seite, Meeting, Ticket). Dass ein Commit in seinem Repo liegt
    # oder ein Kommentar an seinem Ticket hängt, zählt nicht als Verknüpfung.
    einheit, art, ueber = lage(db)
    alle, je = set(einheit.values()), defaultdict(Counter)
    laenge = Counter()
    for z in q("SELECT einheit, sum(length(text) + length(titel)) n FROM satz WHERE einheit<>'' GROUP BY einheit"):
        laenge[z["einheit"]] = z["n"]
    stand, nicht = sichtstand()[1], set(config().get("nicht_sichten", []))
    for e in alle:
        c = je[e.split(":", 1)[0]]
        c[next((k for k in ("fest", "thema", "vermutet", "person") if e in art[k]), "allein")] += 1
        c["gesichtet"] += e in stand and stand[e][0] >= laenge[e]
    summe = lambda c: sum(c[k] for k in ("fest", "thema", "vermutet", "person", "allein"))
    mittel = lambda w: sum(w) / len(w) if w else 0
    aus = ["# Zustand des Netzes", "",
           f"Vernetzt: {mittel([100 * (c['fest'] + c['thema']) / summe(c) for c in je.values()]):.1f} % (Mittel über die Quellen, jede zählt gleich viel)",
           f"Gesichtet: {mittel([100 * c['gesichtet'] / summe(c) for k, c in je.items() if k not in nicht]):.1f} % (ohne {', '.join(sorted(nicht)) or 'Ausnahmen'})",
           f"Themen: {q('SELECT count(*) FROM satz WHERE quelle=?', 'thema')[0][0]}",
           f"Verbindungen zwischen verschiedenen Quellen: {ueber}", "",
           "| Quelle | Einheiten | direkt verbunden | über ein Thema | nur vermutet | nur über Person | allein | gesichtet |", "|---|---|---|---|---|---|---|---|"]
    aus += [f"| {k} | {summe(c)} | {c['fest']} | {c['thema']} | {c['vermutet']} | {c['person']} | {c['allein']} | "
            f"{'-' if k in nicht else c['gesichtet']} |" for k, c in sorted(je.items())]
    gross = q("SELECT eltern, count(*) n FROM satz WHERE eltern IN (SELECT id FROM satz WHERE einheit<>'') GROUP BY eltern HAVING n>1000 ORDER BY n DESC LIMIT 10")
    if gross:
        aus += ["", "## Sehr große Einheiten: Sammelstelle (dann im Adapter `behaelter: True`) oder wirklich ein Dokument?", ""] + [f"- {z['eltern']}: {z['n']} Unterteile" for z in gross]
    liegen = q("SELECT wert FROM info WHERE name='ungelesen'")
    if liegen:
        liegen = json.loads(liegen[0]["wert"])
        aus += ["", f"## Dateien, die kein Adapter liest: {len(liegen)}. Neuer Export oder Anhang?", ""] + [f"- {x}" for x in liegen[:20]]
    aus += ["", "## Verweise ins Leere, häufigste zuerst", ""]
    aus += [f"- {z['wort']}: {z['n']}x, z. B. in {z['v']}" for z in q("SELECT wort, count(*) n, min(von) v FROM offen GROUP BY wort ORDER BY n DESC, wort LIMIT 15")] or ["- keine"]
    aus += ["", "## Stärkste Vermutungen, noch ohne festen Beleg", ""]
    aus += [f"- {z['von']} ~ {z['nach']}: {z['basis']}" for z in q("SELECT * FROM kante WHERE sicher=0 ORDER BY length(basis) DESC, von LIMIT 15")] or ["- keine"]
    aus += ["", "## Beispiele ganz ohne Verbindung", ""]
    aus += ["- " + i for i in sorted(alle - art['fest'] - art['thema'] - art['vermutet'] - art['person'])[:15]] or ["- keine"]
    aus += ["", "## Abgelehnte Datensätze", ""]
    aus += [f"- {z['quelle']}: {z['anzahl']}x {z['grund']}" for z in q("SELECT * FROM abgelehnt ORDER BY anzahl DESC")] or ["- keine"]
    aus += ["", f"Mehrdeutige Personennamen: {q('SELECT wert FROM info WHERE name=?', 'mehrdeutige_personen')[0][0]}"]
    ausgabe("\n".join(aus))


def stichprobe(db, a):
    alle = db.execute("SELECT * FROM kante WHERE art NOT IN ('teil_von','verfasst','beteiligt')").fetchall()
    for k in random.sample(alle, min(a.n, len(alle))):
        ausgabe(f"{k['von']} {k['art']} {k['nach']}  | {k['basis']}")


# ---------- Belege prüfen (nur Code, kein Modell) ----------
def pruefe_antwort(antwort, protokollpfad):
    """Gibt eine Liste von Beanstandungen zurück. Leer heißt: alle Belege halten."""
    db, eng = oeffne_db(), lambda s: re.sub(r"\s+", " ", str(s)).strip()
    p = Path(protokollpfad)
    log = [json.loads(z) for z in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []
    gelesen, zaehlungen = defaultdict(list), {}
    for e in log:
        for x, v, b in e.get("gelesen", []):
            gelesen[x].append((v, b))
        if e["befehl"] in ("zaehle", "rechne"):
            zaehlungen[e["id"]] = e["text"]
    fehler, belege = [], antwort.get("belege") or []
    if antwort.get("gefunden") and not belege:
        fehler.append("Antwort ohne Beleg")
    for b in belege:
        i, z = str(b.get("id", "")), eng(b.get("zitat", ""))
        if i in zaehlungen:
            if not re.search(r"(?<!\d)" + re.escape(z) + r"(?!\d)", eng(zaehlungen[i])) or not z:
                fehler.append(f"{i}: Zahl steht nicht im Ergebnis der Zählung oder Rechnung")
            continue
        if i.startswith(("thema:", "person:")):
            fehler.append(f"{i}: ist nur ein Wegweiser, kein Beleg")
            continue
        s = db.execute("SELECT text, titel, felder FROM satz WHERE id=?", (i,)).fetchone()
        if not s:
            fehler.append(f"{i}: gibt es nicht")
        elif len(z) >= 3 and any(z in eng(t[0][v:e]) for x in set(teile(db, i)) & set(gelesen) if x != i
                                 for t in db.execute("SELECT text FROM satz WHERE id=?", (x,)) for v, e in gelesen[x]):
            continue                            # Zitat steht in einem gelesenen Teil, genannt ist das Ganze
        elif i not in gelesen:
            fehler.append(f"{i}: wurde nicht geöffnet")
        elif len(z) < 3:
            fehler.append(f"{i}: Zitat fehlt")
        elif not any(z in eng(s["text"][v:e]) for v, e in gelesen[i]) and z not in eng(s["titel"]) and z not in eng(s["felder"]):
            fehler.append(f"{i}: Zitat steht nicht im gelesenen Teil")
    for g in antwort.get("vollstaendig_geprueft") or []:
        try:
            wurzel = finde_id(db, g)
        except Fehler:
            fehler.append(f"{g}: gibt es nicht")
            continue
        for x in teile(db, wurzel):
            n = db.execute("SELECT length(text) FROM satz WHERE id=?", (x,)).fetchone()[0]
            bis = 0
            for v, e in sorted(gelesen.get(x, [])):
                bis = max(bis, e) if v <= bis else bis
            if x not in gelesen or bis < n:
                fehler.append(f"{x}: als vollständig geprüft angegeben, aber nicht ganz gelesen")
    if not antwort.get("gefunden") and sum(e["befehl"] in ("suche", "zaehle", "thema", "verwandt", "vorgang", "rechne") for e in log) < 2:
        fehler.append("Nicht gefunden behauptet, aber weniger als zwei Suchen ausgeführt")
    return fehler


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="befehl", required=True)
    for n in ("baue", "frisch", "zustand", "themen"):
        sub.add_parser(n)
    for n in ("suche", "zaehle", "rechne", "abgleich"):
        s = sub.add_parser(n)
        if n == "suche":
            s.add_argument("anfrage")
            s.add_argument("--stand", action="store_true")
        else:
            s.add_argument("--gruppe")
        if n == "abgleich":
            s.add_argument("--zeige", required=True)
            s.add_argument("--dazu", required=True)
            s.add_argument("--dazu-feld", required=True)
            s.add_argument("--dazu-filter", action="append")
        if n == "rechne":
            for f in ("wert", "von-feld", "bis-feld"):
                s.add_argument("--" + f)
        for f in ("quelle", "art", "projekt", "autor", "von", "bis", "text"):
            s.add_argument("--" + f)
        for f in ("angelegt-von", "angelegt-bis"):
            s.add_argument("--" + f)
        s.add_argument("--feld", action="append")
        s.add_argument("--limit", type=int, default=12)
    s = sub.add_parser("oeffne")
    s.add_argument("id")
    s.add_argument("--teile", action="store_true")
    s.add_argument("--gespraech", action="store_true")
    s.add_argument("--umfeld", type=int, default=0)
    s.add_argument("--ab", type=int, default=0)
    sub.add_parser("kennung").add_argument("id")
    s = sub.add_parser("verwandt")
    s.add_argument("id")
    s.add_argument("--quelle")
    s.add_argument("--je-quelle", type=int, default=5)
    s.add_argument("--limit", type=int, default=20)
    s = sub.add_parser("vorgang")
    s.add_argument("id", nargs="+")
    s.add_argument("--tiefe", type=int, default=2, choices=(1, 2, 3))
    s.add_argument("--limit", type=int, default=40)
    sub.add_parser("felder").add_argument("--quelle")
    s = sub.add_parser("register")
    s.add_argument("wort", nargs="*")
    s.add_argument("--art", choices=("verantwortung", "entscheidung"))
    s.add_argument("--limit", type=int, default=80)
    sub.add_parser("merke")
    s = sub.add_parser("sql")
    s.add_argument("abfrage")
    s.add_argument("--limit", type=int, default=60)
    s.add_argument("--breite", type=int, default=300)
    s = sub.add_parser("verbinde")
    s.add_argument("id")
    s.add_argument("--tiefe", type=int, default=1, choices=(1, 2, 3))
    s.add_argument("--limit", type=int, default=40)
    s = sub.add_parser("thema")
    s.add_argument("name")
    s.add_argument("--limit", type=int, default=40)
    s = sub.add_parser("sichte")
    s.add_argument("--quelle")
    s.add_argument("--zeichen", type=int, default=12000)
    sub.add_parser("entdecke").add_argument("--limit", type=int, default=40)
    sub.add_parser("stichprobe").add_argument("n", type=int, nargs="?", default=20)
    s = sub.add_parser("ids")
    s.add_argument("--ort", action="store_true")
    s.add_argument("--zufall", type=int, default=0)
    a = p.parse_args()
    try:
        if a.befehl == "baue":
            return baue()
        if a.befehl == "frisch":
            return frisch()
        db = oeffne_db()
        if a.befehl == "register":
            import register
            protokoll({"befehl": "register"})
            return ausgabe(register.zeige(" ".join(a.wort), a.art, a.limit))
        if a.befehl == "kennung":
            return print(finde_id(db, a.id))
        if a.befehl == "ids":
            zeilen = db.execute("SELECT id, ort, quelle FROM satz WHERE quelle NOT IN ('person', 'thema') ORDER BY id").fetchall()
            if a.zufall:                         # gleich viele je Quelle, damit große Quellen kleine nicht verdrängen
                random.shuffle(zeilen)
                je, rang = Counter(), []
                for z in zeilen:
                    rang.append((je[z["quelle"]], len(rang), z))
                    je[z["quelle"]] += 1
                zeilen = [z for _, _, z in sorted(rang, key=lambda r: r[:2])[:a.zufall]]
            for z in zeilen:
                print(z["id"] + ("\t" + z["ort"] if a.ort else ""))
            return
        if a.befehl in ("verwandt", "vorgang", "felder", "rechne", "abgleich", "sql", "merke"):
            import vorgang
            return getattr(vorgang, a.befehl)(db, a)
        globals()[a.befehl](db, a)
    except (Fehler, ValueError) as e:
        stelle = ""
        if not isinstance(e, Fehler):              # sonst steht nur da, was, aber nicht wo
            for f in traceback.extract_tb(e.__traceback__):
                if Path(f.filename).parent.name == "adapter":
                    stelle = f"{type(e).__name__} im Adapter {Path(f.filename).stem}, Zeile {f.lineno}: "
        print(f"FEHLER: {stelle}{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    import netz                 # dasselbe Modul wie in vorgang.py, sonst käme deren Fehler hier nicht als Fehler an
    netz.main()
