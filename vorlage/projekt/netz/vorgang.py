"""Was gehört zusammen, auch ohne gemeinsame Nummer? Und was lässt sich berechnen? Befehle: verwandt, vorgang, felder, rechne, abgleich, sql, merke.

Drei Sicherheiten: fest (Nummer, Link, Commit), geprüft (von einem Agenten gelesen und bestätigt, steht in gelernt.json),
ähnlich (gleiche seltene Wörter und Wortfolgen, hier berechnet). Ähnliches ist ein Hinweis, nie ein Beleg.
"""
import hashlib, json, math, re, statistics, sys
from collections import Counter, defaultdict
from datetime import date, datetime

import netz

GELERNT = "gelernt.json"
STARK, MITTEL, SCHWACH = 0.6, 0.3, 0.12                 # gemessen an fremden Daten, siehe ENTSCHEIDUNGEN.md
WORT = re.compile(r"(?!\d+\b)[^\W_]{3,}")                 # nackte Zahlen kennzeichnen nichts: HAL-512 ist nicht CON-512
KNOTEN = 40                                              # wer mehr feste Nachbarn hat, ist ein Sammelpunkt und führt überallhin


class Vergleich:
    """Vergleicht Einheiten (Ticket mit Kommentaren, Gespräch, Seite, PR) über ihre kennzeichnenden Wörter."""

    def __init__(self, db):
        self.db, self.df_, self.vek_ = db, {}, {}
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS temp.wortliste USING fts5vocab(main, fts, row)")
        self.menge = max(2, db.execute("SELECT count(*) FROM satz").fetchone()[0])

    def df(self, w):
        if w not in self.df_:
            r = self.db.execute("SELECT doc FROM temp.wortliste WHERE term=?", (w,)).fetchone()
            self.df_[w] = r[0] if r else 0
        return self.df_[w]

    def gewicht(self, w):
        return math.log(self.menge / max(2, self.df(w)))

    def profil(self, e):
        if e in self.vek_:
            return self.vek_[e]
        zeilen = self.db.execute("SELECT titel, text FROM satz WHERE einheit=? OR id=? ORDER BY nr LIMIT 200", (e, e)).fetchall()
        titel = netz.falte(zeilen[0]["titel"]) if zeilen else ""
        text = netz.falte("\n".join(z["text"] for z in zeilen))[:60000]
        n = Counter(WORT.findall(text))
        for w in WORT.findall(titel):
            n[w] += 3
        grenze = max(20, self.menge * 0.05)              # was überall steht, kennzeichnet nichts
        v = {w: (1 + math.log(c)) * self.gewicht(w) for w, c in n.items() if 1 < self.df(w) < grenze and w not in netz.STOPP}
        laenge = math.sqrt(sum(x * x for x in v.values())) or 1
        folge = re.findall(r"[^\W_]+", titel + " . " + text)
        paare = {(a, b) for a, b in zip(folge, folge[1:]) if len(a) > 2 and len(b) > 2 and not (a.isdigit() and b.isdigit()) and a not in netz.STOPP and b not in netz.STOPP}
        self.vek_[e] = {w: x / laenge for w, x in v.items()}, paare
        return self.vek_[e]

    def wert(self, a, b):
        """0 bis etwa 1,3. Gibt auch die Wörter zurück, an denen es liegt."""
        (va, pa), (vb, pb) = self.profil(a), self.profil(b)
        gleich = {w: x * vb[w] for w, x in va.items() if w in vb}
        s = lambda p: sum(min(self.gewicht(x), self.gewicht(y)) for x, y in p)
        folgen = s(pa & pb) / (math.sqrt(s(pa) * s(pb)) or 1) if pa & pb else 0
        return sum(gleich.values()) + folgen, sorted(gleich, key=lambda w: -gleich[w])[:7]

    def aehnliche(self, e, quelle=None, holen=150):
        v, _ = self.profil(e)
        worte = sorted(v, key=lambda w: -v[w])[:50]
        if not worte:
            return []
        eltern = {z[0] for z in self.db.execute("SELECT eltern FROM satz WHERE id=?", (e,))}
        zeilen = self.db.execute("SELECT s.id, s.einheit FROM fts JOIN satz s ON s.nr=fts.rowid WHERE fts MATCH ? AND s.quelle NOT IN ('person','thema')"
                                 + (" AND s.quelle=?" if quelle else "") + " ORDER BY bm25(fts, 2.0, 1.0) LIMIT ?",
                                 (" OR ".join(f'"{w}"' for w in worte), *([quelle] if quelle else []), holen)).fetchall()
        kandidaten = dict.fromkeys(z["einheit"] for z in zeilen if z["einheit"] and z["einheit"] != e and z["einheit"] not in eltern)
        return sorted(((*self.wert(e, k), k) for k in kandidaten), reverse=True, key=lambda x: x[0])


def einheit(db, i):
    return db.execute("SELECT einheit FROM satz WHERE id=?", (i,)).fetchone()[0] or i


def gelernt():
    p = netz.HIER / GELERNT
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    except ValueError as e:
        raise netz.Fehler(f"{GELERNT} ist kein gültiges JSON: {e}")


def urteile(db):
    """Geprüfte Verbindungen je Einheit: {a: {b: (gehört zusammen?, Grund, seit)}}. Das neueste Urteil gilt."""
    aus = defaultdict(dict)
    for g in gelernt():
        try:
            a, b = (einheit(db, netz.finde_id(db, g[k])) for k in ("von", "nach"))
        except netz.Fehler:
            continue                                     # Datensatz gibt es nicht mehr
        aus[a][b] = aus[b][a] = (g.get("gleich", True), g.get("grund", ""), g.get("seit", ""))
    return aus


def feste(db, e):
    """Feste Nachbarn einer Einheit, ohne Personen, Themen und Behälter."""
    ids = [z[0] for z in db.execute("SELECT id FROM satz WHERE einheit=? OR id=? LIMIT 400", (e, e))]
    aus = {}
    for n in range(0, len(ids), 200):
        teil = ids[n:n + 200]
        frage = ",".join("?" * len(teil))
        for z in db.execute(f"SELECT k.nach AS n, k.art, k.basis FROM kante k WHERE k.sicher=1 AND k.von IN ({frage}) "
                            f"UNION SELECT k.von, k.art, k.basis FROM kante k WHERE k.sicher=1 AND k.nach IN ({frage})", (*teil, *teil)):
            if not z["n"].startswith(("person:", "thema:")):
                ziel = db.execute("SELECT einheit FROM satz WHERE id=?", (z["n"],)).fetchone()
                if ziel and ziel[0] and ziel[0] != e:
                    aus.setdefault(ziel[0], f"{z['art']} {z['basis']}".strip())
    return aus


def stufe(wert):
    return "stark ähnlich" if wert >= STARK else "ähnlich" if wert >= MITTEL else "schwach ähnlich"


def zeile(db, i, grund):
    z = db.execute("SELECT id, art, titel, text, sort, autor FROM satz WHERE id=?", (i,)).fetchone()
    kopf = z["titel"] or re.sub(r"\s+", " ", z["text"])
    return f"{z['sort'][:16] or 'ohne Datum':<16}  {i}  [{z['art']}, {z['autor'] or '-'}] {kopf[:110]}\n{'':18}{grund}"


def verwandt(db, a):
    i = netz.finde_id(db, a.id)
    e, v = einheit(db, i), Vergleich(db)
    fest, urteil, je, gezeigt = feste(db, e), urteile(db).get(einheit(db, i), {}), Counter(), []
    netz.ausgabe(f"Gehört inhaltlich zu {e}, das Ähnlichste zuerst, höchstens {a.je_quelle} je Quelle. Ähnlich ist nur ein Hinweis: öffnen und prüfen.")
    for wert, worte, k in v.aehnliche(e, a.quelle):
        q = k.split(":")[0]
        if wert < SCHWACH or je[q] >= a.je_quelle or len(gezeigt) >= a.limit or urteil.get(k, (True,))[0] is False:
            continue
        je[q] += 1
        gezeigt.append(k)
        netz.ausgabe(zeile(db, k, ("FEST: " + fest[k] + " | " if k in fest else "GEPRÜFT: " + urteil[k][1] + " | " if k in urteil else "")
                           + f"{stufe(wert)} ({wert:.2f}): {', '.join(worte)}"))
    if not gezeigt:
        netz.ausgabe("Nichts Ähnliches. Mit suche und anderen Wörtern weitermachen.")
    netz.protokoll({"befehl": "verwandt", "id": i, "ids": gezeigt})


def vorgang(db, a):
    """Alles, was zum selben Vorgang gehört, quer über die Quellen: Gespräch, Ticket, PR, Build, Testfall, Seite."""
    start = [einheit(db, netz.finde_id(db, x)) for x in a.id]
    v, urteil = Vergleich(db), urteile(db)
    drin, grund = dict.fromkeys(start, 0), {s: "Ausgangspunkt" for s in start}
    offen, wackelig, sammel = list(start), {}, {}
    while offen:
        e = offen.pop(0)
        tiefe = drin[e]
        if tiefe >= a.tiefe:
            continue
        nachbarn = feste(db, e)
        if len(nachbarn) > KNOTEN and e not in start:
            sammel[e] = len(nachbarn)
            continue
        for k, (ja, warum, seit) in urteil.get(e, {}).items():
            if ja:
                nachbarn[k] = f"GEPRÜFT {seit}: {warum}"
        for k, warum in nachbarn.items():
            if urteil.get(e, {}).get(k, (True,))[0] and k not in drin and len(drin) < 200:
                drin[k], grund[k] = tiefe + 1, f"{'' if warum.startswith('GEPRÜFT') else 'FEST: '}{warum}  (von {e})"
                offen.append(k)
        if tiefe == 0 or e in start:
            je = Counter()
            for wert, worte, k in v.aehnliche(e):
                q = k.split(":")[0]
                if k in drin or wert < SCHWACH or je[q] >= 4 or urteil.get(e, {}).get(k, (True,))[0] is False:
                    continue
                je[q] += 1
                text = f"{stufe(wert)} ({wert:.2f}) zu {e}: {', '.join(worte)}"
                if wert >= STARK and len(drin) < 200:
                    drin[k], grund[k] = tiefe + 1, text
                    offen.append(k)
                elif wackelig.get(k, (0,))[0] < wert:
                    wackelig[k] = wert, text
    sort = lambda i: db.execute("SELECT sort FROM satz WHERE id=?", (i,)).fetchone()[0]
    je_quelle = Counter(k.split(":")[0] for k in drin)
    fehlt = [z[0] for z in db.execute("SELECT DISTINCT quelle FROM satz WHERE quelle NOT IN ('person','thema')") if z[0] not in je_quelle]
    netz.ausgabe(f"Vorgang um {', '.join(start)}: {len(drin)} Stellen, {dict(je_quelle)}, nach Zeit")
    if fehlt:
        netz.ausgabe("Aus diesen Quellen gehört bisher nichts sicher dazu, bitte gezielt nachsehen: " + ", ".join(fehlt))
    zeigen = sorted(sorted(drin, key=lambda i: drin[i])[:a.limit], key=sort)
    netz.ausgabe("")
    for i in zeigen:
        netz.ausgabe(zeile(db, i, grund[i]))
    if len(drin) > len(zeigen):
        netz.ausgabe(f"... {len(drin) - len(zeigen)} weitere, mit --limit {len(drin)} alle")
    unsicher = sorted((k for k in wackelig if k not in drin), key=lambda k: -wackelig[k][0])[:12]
    if unsicher:
        netz.ausgabe("\nVIELLEICHT dazu, öffnen und selbst entscheiden:")
        for k in unsicher:
            netz.ausgabe(zeile(db, k, wackelig[k][1]))
    for e, n in sammel.items():
        netz.ausgabe(f"Nicht weiterverfolgt: {e} hat {n} feste Verbindungen, das ist ein Sammelpunkt")
    netz.protokoll({"befehl": "vorgang", "id": start[0], "ids": zeigen + unsicher})


# ---------- Rechnen ----------
def zeitpunkt(w):
    s = netz.zeitwert(w)
    try:
        return datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def zahl(w):
    if isinstance(w, bool) or w in (None, ""):
        return None
    if isinstance(w, (int, float)):
        return float(w)
    m = re.fullmatch(r"\s*(-?\d+(?:[.,]\d+)?)\s*\D{0,12}", str(w))
    return float(m[1].replace(",", ".")) if m else None


def felder(db, a):
    """Welche Angaben gibt es, und womit lässt sich rechnen?"""
    menge, bsp, gesamt = Counter(), defaultdict(Counter), Counter()
    for z in db.execute("SELECT quelle, art, felder FROM satz WHERE quelle NOT IN ('person','thema')" + (" AND quelle=?" if a.quelle else ""), (a.quelle,) if a.quelle else ()):
        gesamt[z["quelle"], z["art"]] += 1
        for k, w in json.loads(z["felder"]).items():
            if w not in (None, "", []):
                menge[z["quelle"], z["art"], k] += 1
                if len(bsp[z["quelle"], z["art"], k]) < 300:
                    bsp[z["quelle"], z["art"], k][str(w)[:40]] += 1
    for (q, art), n in sorted(gesamt.items()):
        netz.ausgabe(f"\n{q}, {art}: {n}   (für sql: {re.sub(chr(92) + 'W+', '_', netz.falte(f'{q}_{art}'))})")
        alle = sorted(((-c, k) for (q2, a2, k), c in menge.items() if (q2, a2) == (q, art)))
        if len(alle) > 40:                       # Überschriften freier Seiten werden leicht zu Tausenden Feldern
            netz.ausgabe(f"  {len(alle)} Felder, gezeigt die 40 häufigsten")
        for c, k in alle[:40]:
            c, b = -c, bsp[q, art, k]
            netz.ausgabe(f"  {k}{f' [in sql: {spalte(k)}]' if spalte(k) != k else ''} ({c / n:.0%}): " + ", ".join(w for w, _ in b.most_common(4)) + (" ..." if len(b) > 4 else ""))
    netz.protokoll({"befehl": "felder"})


def rechne(db, a):
    """Dauer oder Zahlenwert auswerten: Anzahl, Median, Mittel, 90 %, Maximum, je Gruppe."""
    if bool(a.wert) == bool(a.von_feld and a.bis_feld):
        raise netz.Fehler("Entweder --wert FELD oder --von-feld A --bis-feld B. Welche Felder es gibt, zeigt: felder")
    wo, p = netz.filter_sql(a)
    gruppen, alle, fehlt, arten = defaultdict(list), [], 0, Counter()
    for z in db.execute(f"SELECT s.* FROM satz s WHERE {wo}", p):
        f = {"erstellt": z["erstellt"], "zeit": z["zeit"], **json.loads(z["felder"])}
        if a.wert:
            w = zahl(f.get(a.wert))
        else:
            v, b = zeitpunkt(f.get(a.von_feld)), zeitpunkt(f.get(a.bis_feld))
            w = (b - v).total_seconds() / 60 if v and b else None
        if w is None:
            fehlt += 1
            continue
        arten[z["art"]] += 1
        t = zeitpunkt(z["erstellt"] or z["sort"])
        g = "" if not a.gruppe else z["sort"][:7] if a.gruppe == "monat" else f"{t.isocalendar()[0]}-W{t.isocalendar()[1]:02}" if a.gruppe == "woche" and t else \
            f"{t.hour:02} Uhr" if a.gruppe == "stunde" and t else z[a.gruppe] if a.gruppe in ("quelle", "art", "projekt", "autor") else f.get(a.gruppe)
        alle.append((w, z["id"]))
        for x in g if isinstance(g, list) else [g]:
            gruppen[str(x) if x not in (None, "") else "(leer)"].append(w)
    if not alle:
        raise netz.Fehler(f"Kein Datensatz mit verwertbarem Wert ({fehlt} ohne). Welche Felder es gibt, zeigt: felder")
    r = lambda x: f"{x:.1f}".rstrip("0").rstrip(".")

    def kenn(w):
        w = sorted(w)
        return (f"Anzahl {len(w)}, Summe {r(sum(w))}, Median {r(statistics.median(w))}, Mittel {r(sum(w) / len(w))}, "
                f"90 % bis {r(w[max(0, math.ceil(len(w) * .9) - 1)])}, größter {r(w[-1])}")
    einheit_ = "" if a.wert else " (Minuten)"
    filt = {k: v for k, v in vars(a).items() if v and k not in ("befehl", "limit")}
    zeilen = [f"Gesamt{einheit_}: {kenn([w for w, _ in alle])}"]
    if fehlt:
        zeilen.append(f"Ohne verwertbaren Wert: {fehlt}")
    if len(arten) > 1:
        zeilen.append("Achtung, verschiedene Arten: " + ", ".join(f"{k} {n}" for k, n in arten.most_common()) + ". Mit --art eingrenzen.")
    if a.gruppe:
        nach = sorted(gruppen.items(), key=(lambda x: x[0]) if a.gruppe in ("monat", "woche", "stunde") else (lambda x: -sum(x[1])))
        zeilen += [f"{k}: {kenn(w)}" for k, w in nach[-60 if a.gruppe in ("monat", "woche", "stunde") else 0:][:60]]
    text = "\n".join(zeilen)
    kennung = "rechnung:" + hashlib.sha256(json.dumps([filt, text], sort_keys=True).encode()).hexdigest()[:10]
    netz.ausgabe(f"{kennung}\nFilter: {json.dumps(filt, ensure_ascii=False)}\n{text}\nGrößte Werte:"
                 + "".join(f"\n  {r(w)}  {i}" for w, i in sorted(alle, reverse=True)[:6]))
    netz.protokoll({"befehl": "rechne", "id": kennung, "filter": filt, "text": text})


def abgleich(db, a):
    """Je Datensatz der Auswahl das neueste verbundene Gegenstück: Was sagt die Pflege, was sagt der letzte Nachweis?"""
    wo, p = netz.filter_sql(a)
    menge = db.execute(f"SELECT s.* FROM satz s WHERE {wo} ORDER BY s.nr", p).fetchall()
    if not menge:
        raise netz.Fehler("Die Auswahl ist leer. " + netz.hinweis_null(db, a))
    wert = lambda z, f: str({"titel": z["titel"], "zeit": z["zeit"], "projekt": z["projekt"], **json.loads(z["felder"])}.get(f) or "(leer)") if f else ""
    kreuz = defaultdict(list)
    for z in menge:
        nah = {x[0] for x in db.execute("SELECT nach FROM kante WHERE von=? AND sicher=1 UNION SELECT von FROM kante WHERE nach=? AND sicher=1", (z["id"], z["id"]))}
        partner = [q for q in (db.execute("SELECT * FROM satz WHERE id=?", (x,)).fetchone() for x in nah) if q["art"] == a.dazu]
        partner = [q for q in partner if not a.dazu_filter or all(wert(q, f.split("=", 1)[0]).casefold() == f.split("=", 1)[-1].casefold() for f in a.dazu_filter)]
        neu = max(partner, key=lambda q: (q["sort"], q["nr"]), default=None)
        kreuz[wert(z, a.zeige), wert(neu, a.dazu_feld) if neu else f"kein {a.dazu}"].append((z, neu))
    filt = {k: v for k, v in vars(a).items() if v and k not in ("befehl", "limit")}
    zeilen = [f"Gesamt: {len(menge)}"] + [f"{a.zeige} {x} | {a.dazu} {y}: {len(l)}" for (x, y), l in sorted(kreuz.items(), key=lambda k: -len(k[1]))]
    text = "\n".join(zeilen)
    kennung = "rechnung:" + hashlib.sha256(json.dumps([filt, text], sort_keys=True).encode()).hexdigest()[:10]
    netz.ausgabe(f"{kennung}\nFilter: {json.dumps(filt, ensure_ascii=False)}\nJe Datensatz zählt das neueste verbundene {a.dazu}.\n{text}")
    for (x, y), l in sorted(kreuz.items(), key=lambda k: len(k[1])):
        netz.ausgabe(f"\n{x} | {y}, gezeigt {min(len(l), a.limit)} von {len(l)}:")
        for z, neu in l[:a.limit]:
            netz.ausgabe(f"  {z['id']}  {z['titel'][:80]}" + (f"  <- {neu['sort'][:16]} {neu['id']}" if neu else ""))
    netz.protokoll({"befehl": "rechne", "id": kennung, "filter": filt, "text": text})


# ---------- Freie Auswertung ----------
class Median:
    def __init__(self):
        self.w = []

    def step(self, w):
        if isinstance(w, (int, float)):
            self.w.append(w)

    def finalize(self):
        return statistics.median(self.w) if self.w else None


WORTE = set("all and as by case check commit create default delete desc distinct drop else end exists from group having if in index insert into is join key left limit "
            "not null on or order primary references row select set table then to transaction union unique update using values when where with".split())


def spalte(feld):
    """Name eines Feldes als Spalte. Wörter, die SQL selbst benutzt, bekommen einen Unterstrich: commit_."""
    s = re.sub(r"\W+", "_", netz.falte(feld)).strip("_") or "feld"
    return s + "_" if s in WORTE or s[0].isdigit() else s


def tabellen(db):
    """Je Quelle und Art eine Tabelle mit allen Feldern als Spalten, etwa jenkins_build oder jira_ticket. Gibt {Name: Spalten} zurück."""
    felder_, aus = defaultdict(dict), {}
    for z in db.execute("SELECT DISTINCT s.quelle q, s.art a, j.key k FROM satz s, json_each(s.felder) j WHERE s.quelle NOT IN ('person','thema')"):
        if len(felder_[z["q"], z["a"]]) < 1500:             # mehr Spalten kann SQLite nicht
            felder_[z["q"], z["a"]][z["k"]] = 1
    for z in db.execute("SELECT DISTINCT quelle q, art a FROM satz WHERE quelle NOT IN ('person','thema')"):
        felder_[z["q"], z["a"]]
    fest = ("id", "titel", "text", "erstellt", "zeit", "autor", "projekt", "eltern", "einheit")
    text = lambda s: "'" + s.replace("'", "''") + "'"
    for (q, art), namen in felder_.items():
        name, spalten = re.sub(r"\W+", "_", netz.falte(f"{q}_{art}")), {}
        for k in namen:
            s = spalte(k)
            while s in spalten or s in fest:
                s += "_"
            spalten[s] = k
        db.execute(f'CREATE TEMP VIEW IF NOT EXISTS "{name}" AS SELECT {", ".join(fest)}' + "".join(
            f", json_extract(felder, {text('$.' + json.dumps(k, ensure_ascii=False))}) AS \"{s}\"" for s, k in spalten.items())
            + f" FROM satz WHERE quelle={text(q)} AND art={text(art)}")
        aus[name] = [*fest, *spalten]
    # ohne Richtung: jede feste Verbindung steht in beide Richtungen, gelernte sind dabei
    db.execute("CREATE TEMP TABLE IF NOT EXISTS gelernt(a TEXT, b TEXT, grund TEXT)")
    if not db.execute("SELECT 1 FROM temp.gelernt LIMIT 1").fetchone():
        db.executemany("INSERT INTO temp.gelernt VALUES(?,?,?)", [(a, b, g) for a, l in urteile(db).items() for b, (ja, g, _) in l.items() if ja])
    db.execute("CREATE TEMP VIEW IF NOT EXISTS verbunden AS SELECT von AS a, nach AS b, art, basis FROM kante WHERE sicher=1 AND nach NOT LIKE 'person:%' "
               "UNION ALL SELECT nach, von, art, basis FROM kante WHERE sicher=1 AND nach NOT LIKE 'person:%' UNION ALL SELECT a, b, 'geprüft', grund FROM temp.gelernt")
    return aus


def sql(db, a):
    """Freie, nur lesende Auswertung in SQL über die Tabellen des Netzes."""
    namen = tabellen(db)
    minuten = lambda v, b: (lambda x, y: (y - x).total_seconds() / 60 if x and y else None)(zeitpunkt(v), zeitpunkt(b))
    db.create_function("minuten", 2, minuten, deterministic=True)
    db.create_aggregate("median", 1, Median)
    import sqlite3
    import time
    erlaubt = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, 33}      # 33: WITH RECURSIVE
    db.set_authorizer(lambda was, *r: sqlite3.SQLITE_OK if was in erlaubt else sqlite3.SQLITE_DENY)
    ende = time.time() + 60
    db.set_progress_handler(lambda: time.time() > ende, 100000)
    try:
        c = db.execute(a.abfrage)
        zeilen = c.fetchmany(a.limit + 1)
    except (sqlite3.Error, sqlite3.Warning) as e:             # Warning: zwei Befehle auf einmal unter Python 3.10
        if "interrupted" in str(e):
            raise netz.Fehler("Dauert länger als eine Minute. Rechne in kleineren Schritten oder verbinde über id statt über Textvergleiche.")
        raise netz.Fehler(f"{e}. Tabellen: {', '.join(sorted(namen))}, dazu verbunden(a, b, art, basis). Spalten zeigt: felder")
    finally:
        db.set_authorizer(lambda *r: sqlite3.SQLITE_OK)       # None versteht erst Python 3.11
        db.set_progress_handler(None, 0)
    if c.description is None:
        raise netz.Fehler("Nur SELECT ist möglich.")
    form = lambda w: "" if w is None else f"{w:.2f}".rstrip("0").rstrip(".") if isinstance(w, float) else re.sub(r"\s+", " ", str(w))[:a.breite]
    text = "\n".join([" | ".join(d[0] for d in c.description)] + [" | ".join(map(form, z)) for z in zeilen[:a.limit]])[:24000]
    kennung = "rechnung:" + hashlib.sha256((a.abfrage + text).encode()).hexdigest()[:10]
    netz.ausgabe(f"{kennung}\n{text}" + (f"\n... mehr als {a.limit} Zeilen, mit --limit mehr" if len(zeilen) > a.limit else f"\n({len(zeilen)} Zeilen)"))
    netz.protokoll({"befehl": "rechne", "id": kennung, "filter": {"sql": a.abfrage}, "text": text})


# ---------- Lernen ----------
def pruefe_verbindungen(db, vorschlaege, geoeffnet):
    """Nur was wirklich gelesen wurde, darf gelernt werden. Behälter und dieselbe Einheit zählen nicht."""
    gut, gelesen = [], {einheit(db, i) for i in geoeffnet if db.execute("SELECT 1 FROM satz WHERE id=?", (i,)).fetchone()}
    for g in vorschlaege if isinstance(vorschlaege, list) else []:
        try:
            a, b = (einheit(db, netz.finde_id(db, str(g[k]))) for k in ("von", "nach"))
        except (netz.Fehler, KeyError, TypeError):
            continue
        grund = re.sub(r"\s+", " ", str(g.get("grund", ""))).strip()[:200]
        if a != b and a in gelesen and b in gelesen and len(grund) >= 10 and not {a.split(":")[0], b.split(":")[0]} & {"person", "thema"}:
            gut.append({"von": a, "nach": b, "gleich": g.get("gleich") is not False, "grund": grund})
    return gut


def merke(db, a):
    """Nimmt geprüfte Verbindungen als JSON-Liste von der Eingabe und schreibt sie nach gelernt.json."""
    neu, alt = json.loads(sys.stdin.read()), gelernt()
    schluessel = lambda g: frozenset((g["von"], g["nach"]))
    da, n = {schluessel(g): g for g in alt}, 0
    for g in neu:
        if schluessel(g) in da and da[schluessel(g)].get("gleich", True) == g["gleich"]:
            continue
        da.pop(schluessel(g), None)
        da[schluessel(g)] = {**g, "seit": date.today().isoformat()}
        n += 1
    ziel = netz.HIER / GELERNT
    ziel.with_suffix(".neu").write_text(json.dumps(list(da.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    ziel.with_suffix(".neu").replace(ziel)
    print(f"{n} neue Verbindungen gelernt, {len(da)} insgesamt.")
