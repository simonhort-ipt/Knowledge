#!/usr/bin/env python3
"""Liest Confluence-Auszüge aus JSONL oder JSON und zerlegt sie entlang ihrer Struktur.

Im Adapter:
    from confluence import lies_confluence
    def lies(ordner):
        yield from lies_confluence(ordner, "confluence")

Eine Zeile darf eine ganze Seite, ein fertiger Abschnitt oder ein Kommentar sein. Felder werden selbst erkannt.
Heißt etwas anders, hilft: lies_confluence(ordner, "confluence", felder={"text": "mein.feld"})

    python netz/confluence.py ORDNER      zeigt, was erkannt wurde. Gibt nur Feldnamen und Zahlen aus, keine Inhalte.
"""
import json, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zerlegen import datum, format_von, verlorene_woerter, zerlege

FELDER = {
    "id": "id content_id contentId record_id key",
    "seite": "page_id pageId container.id container_id parent_page_id page.id source_page_id pageid",
    "titel": "title page_title pageTitle page.title name container.title",
    "text": "body.storage.value body.view.value body.export_view.value body.value body_storage body_html storage html content.value markdown body content text body_text plain_text",
    "adresse": "url webui_url web_url _links.webui links.webui link permalink",
    "geaendert": "version.when version.createdAt updated updated_at modified modified_at last_modified lastModified last_updated updatedAt history.lastUpdated.when",
    "erstellt": "history.createdDate created created_at createdAt created_date date",
    "autor": "version.by history.createdBy author updated_by last_modified_by modified_by creator created_by",
    "mail": "author_email email version.by.email creator_email",
    "bereich": "space.key space_key spaceKey space.name space",
    "typ": "type record_type kind content_type art",
    "eltern": "ancestors parent_id parentId parent.id parent",
    "schlagworte": "metadata.labels.results labels tags",
    "kopf": "heading_path section_path headings heading section section_title breadcrumb",
    "nummer": "section_index chunk_index order position seq index",
    "status": "status state",
    "stelle": "inline_selection inlineProperties.originalSelection extensions.inlineProperties.originalSelection properties.inlineOriginalSelection original_selection selection",
    "geloest": "resolved resolution.status extensions.resolution.status resolution_status",
}
SEITE_NAMEN = {"page", "blogpost", "seite", "blog"}


def hole(d, pfad):
    for t in pfad.split("."):
        d = d.get(t) if isinstance(d, dict) else None
    return d if d not in ("", [], {}) else None


def iso(w):
    """Zeitangabe als ISO-Text. Versteht auch Sekunden oder Millisekunden seit 1970 und ausgeschriebene Daten."""
    if isinstance(w, bool) or w is None:
        return ""
    if isinstance(w, (int, float)) or re.fullmatch(r"\d{10}|\d{13}", str(w)):
        z = float(w)
        return datetime.fromtimestamp(z / 1000 if z > 1e11 else z, timezone.utc).isoformat(timespec="seconds")
    w = str(w).strip()
    return w if re.match(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}|$)", w) else datum(w) or ""


class Leser:
    def __init__(self, felder=None):
        self.namen = {k: v.split() for k, v in FELDER.items()}
        for k, v in (felder or {}).items():
            if k not in self.namen:
                raise ValueError(f"Unbekannte Angabe {k}. Möglich: {', '.join(self.namen)}")
            self.namen[k] = [v]
        self.genutzt = defaultdict(Counter)

    def __call__(self, d, k):
        for p in self.namen[k]:
            w = hole(d, p)
            if w is not None and not (k == "text" and not isinstance(w, str)):
                self.genutzt[k][p] += 1
                return w
        return None


def zeilen(ordner):
    ordner = Path(ordner)
    dateien = [ordner] if ordner.is_file() else sorted(p for p in ordner.rglob("*") if p.suffix in (".jsonl", ".ndjson", ".json"))
    if not dateien:
        raise ValueError(f"Keine JSONL- oder JSON-Dateien in {ordner}")
    for p in dateien:
        text = p.read_text(encoding="utf-8-sig")
        if p.suffix == ".json":
            d = json.loads(text)
            d = next((d[k] for k in ("results", "pages", "items", "records", "data") if isinstance(d.get(k), list)), [d]) if isinstance(d, dict) else d
            for n, x in enumerate(d, 1):
                yield p, n, x
        else:
            for n, z in enumerate(text.split("\n"), 1):     # nicht splitlines: U+2028 kommt in Seitentexten vor
                if z.strip():
                    try:
                        yield p, n, json.loads(z)
                    except ValueError:
                        raise ValueError(f"{p.name}, Zeile {n}: kein gültiges JSON")


def person(w, mail=None):
    if isinstance(w, dict):
        return {"name": str(hole(w, "displayName") or hole(w, "publicName") or hole(w, "name") or hole(w, "username") or ""),
                "mail": str(hole(w, "email") or hole(w, "mail") or mail or "")}
    return {"name": str(w), "mail": str(mail or "")} if w else None


def mit_kommentaren(quelle):
    """Manche Auszüge legen Kommentare in die Seite hinein. Sie werden wie eigene Zeilen behandelt."""
    for datei, n, d in quelle:
        yield datei, n, d
        if not isinstance(d, dict):
            continue
        for k in filter(None, (hole(d, p) for p in ("comments", "comments.results", "children.comment.results", "kommentare"))):
            for nr, c in enumerate(k if isinstance(k, list) else [], 1):
                if isinstance(c, dict):
                    seite = d.get("id") or d.get("page_id") or d.get("pageId")
                    yield datei, n, {"id": f"{seite}-{nr}", **c, "type": "comment", "page_id": seite}


def sammle(ordner, felder=None):
    """Seiten und Kommentare, je Kennung der neueste Stand über alle Snapshots."""
    f, seiten, kommentare, uebergangen = Leser(felder), {}, {}, Counter()
    for datei, n, d in mit_kommentaren(zeilen(ordner)):
        if not isinstance(d, dict):
            uebergangen["keine Objekte"] += 1
            continue
        typ, i, s, text = str(f(d, "typ") or "").casefold(), f(d, "id"), f(d, "seite"), f(d, "text")
        if str(f(d, "status") or "").casefold() in ("trashed", "deleted", "draft"):
            uebergangen["gelöscht oder Entwurf"] += 1
            continue
        if i is None and s is None:
            uebergangen["ohne Kennung"] += 1
            continue
        stand = iso(f(d, "geaendert")) or iso(f(d, "erstellt"))
        z = {"d": d, "ort": f"{datei.name}:{n}", "stand": stand, "text": text or ""}
        if "comment" in typ or "kommentar" in typ:
            alt = kommentare.get(str(i))
            if not alt or (stand, str(datei)) >= (alt["stand"], alt["datei"]):
                kommentare[str(i)] = {**z, "seite": str(s) if s is not None else None, "datei": str(datei)}
            continue
        abschnitt = s is not None and i is not None and str(s) != str(i) and typ not in SEITE_NAMEN or (f(d, "kopf") is not None or f(d, "nummer") is not None)
        kennung = str(s if s is not None and abschnitt else i if i is not None else s)
        if abschnitt and s is None:                        # Kennung wie 123#4 oder 123_4: vorn steht die Seite
            kennung = re.split(r"[#/:_]", kennung)[0]
        fassung = seiten.setdefault(kennung, {}).setdefault(str(datei), {"stand": "", "zeilen": []})
        fassung["stand"] = max(fassung["stand"], stand)
        fassung["zeilen"].append((bool(abschnitt), z))
    return f, {k: max(v.items(), key=lambda x: (x[1]["stand"], x[0]))[1] for k, v in seiten.items()}, kommentare, uebergangen


def saetze(ordner, quelle, felder=None, bericht=None):
    f, seiten, kommentare, uebergangen = sammle(ordner, felder)
    bericht = bericht if bericht is not None else {}
    bericht.update(erkannt=f.genutzt, uebergangen=uebergangen, seiten=len(seiten), kommentare=len(kommentare), formate=Counter(), arten=Counter(),
                   rollen=Counter(), verlust={}, laenge={}, verwaist=0, datiert=0)
    if not any(z["text"].strip() for s in seiten.values() for _, z in s["zeilen"]):
        namen = sorted({k for _, _, d in list(zeilen(ordner))[:50] if isinstance(d, dict) for k in d})
        raise ValueError(f"Kein Seitentext gefunden. Vorhandene Felder: {', '.join(namen)}. Das richtige mit felder={{\"text\": \"...\"}} angeben.")
    for bereich in sorted({str(f(z["d"], "bereich")) for s in seiten.values() for _, z in s["zeilen"][:1] if f(z["d"], "bereich")}):
        yield {"id": f"{quelle}:bereich/{bereich}", "klasse": "kuratiert", "art": "bereich", "titel": f"Bereich {bereich}", "text": "", "ort": "Bereich", "behaelter": True}
    for kennung, s in seiten.items():
        reihe = s["zeilen"]
        ganz = [z for a, z in reihe if not a]
        ganz.sort(key=lambda z: z["stand"], reverse=True)      # mehrere Versionen in einer Datei: die neueste gilt
        teile = [z for a, z in reihe if a]
        kopfzeile = (ganz or teile)[0]
        d, pid = kopfzeile["d"], f"{quelle}:{kennung}"
        titel, bereich = str(f(d, "titel") or kennung), f(d, "bereich")
        ahnen = f(d, "eltern")
        ahnen = ahnen if isinstance(ahnen, list) else [ahnen] if ahnen else []
        oben = [str(a.get("title", "")) if isinstance(a, dict) else "" for a in ahnen]
        eltern_id = (ahnen[-1].get("id") if isinstance(ahnen[-1], dict) else ahnen[-1]) if ahnen else None
        lab = f(d, "schlagworte") or []
        lab = [str(x.get("name") or x.get("label") or "") if isinstance(x, dict) else str(x) for x in lab] if isinstance(lab, list) else [str(lab)]
        stand = s["stand"] or None
        # Nur der gesamte Text ODER die fertigen Abschnitte, nie beides
        if any(z["text"].strip() for z in ganz):
            quellen = [((), z) for z in ganz[:1]]
        else:
            teile.sort(key=lambda z: x if isinstance(x := f(z["d"], "nummer"), (int, float)) else 0)
            quellen = []
            for z in teile:
                k = f(z["d"], "kopf")
                k = [str(x.get("title") or x.get("text") or "") if isinstance(x, dict) else str(x) for x in k] if isinstance(k, list) \
                    else re.split(r"\s*(?:>|»|›|/{2})\s*", str(k)) if k else []
                quellen.append((tuple(x for x in k if x and x != titel), z))
        stuecke, links, belegt = [], [], Counter()
        for pfad, z in quellen:
            if not z["text"].strip():
                continue
            art = format_von(z["text"])
            st, li = zerlege(z["text"], titel, art, pfad, stand)
            links += li
            bericht["formate"][art] += 1
            fehlt = verlorene_woerter(z["text"], st, art)
            if len(fehlt) > max(3, 0.02 * len(set(re.findall(r"\w{3,}", z["text"].casefold())))):
                bericht["verlust"][pid] = len(fehlt)
            for x in st:
                belegt[x["schluessel"]] += 1
                if belegt[x["schluessel"]] > 1:
                    x["schluessel"] += f"~{belegt[x['schluessel']]}"
                stuecke.append((x, z["ort"]))
        bericht["laenge"][pid] = sum(len(z["text"]) for _, z in quellen)
        autor = person(f(d, "autor"), f(d, "mail"))
        zeit = iso(f(d, "erstellt")) or stand
        adresse = f(d, "adresse")
        yield {"id": pid, "klasse": "kuratiert", "art": "seite", "titel": titel, "text": "", "ort": kopfzeile["ort"], "zeit": zeit, "geaendert": stand,
               "autor": autor, "projekt": str(bereich or ""), "eltern": f"{quelle}:bereich/{bereich}" if bereich else None,
               "schluessel": [f"seite:{titel}"] + ([str(adresse)] if adresse else []),
               "verbindungen": [[f"seite:{x}", "verlinkt"] for x in dict.fromkeys(links) if x != titel]
               + ([[f"{quelle}:{eltern_id}", "unterseite_von"]] if eltern_id is not None and str(eltern_id) in seiten else []),
               "felder": {k: v for k, v in (("liegt_unter", " > ".join(filter(None, oben))), ("schlagworte", [x for x in lab if x])) if v}}
        for x, ort in stuecke:
            bericht["arten"][x["art"]] += 1
            bericht["rollen"][x["rolle"] or "ohne"] += 1
            bericht["datiert"] += bool(x["zeit"])
            yield {"id": f"{pid}#{x['schluessel']}", "klasse": "kuratiert", "art": x["art"], "titel": " > ".join([titel, *x["pfad"]]), "text": x["text"],
                   "ort": f"{ort}#{x['schluessel']}", "autor": autor, "eltern": pid,
                   # Eigenes Datum im Text geht vor: sonst gilt ein alter Beschluss als neu, weil die Seite gestern bearbeitet wurde
                   **({"zeit": x["zeit"]} if x["zeit"] else {"zeit": zeit, "geaendert": stand}),
                   "felder": {**x["felder"], **({"rolle": x["rolle"]} if x["rolle"] else {})}}
    for i, k in kommentare.items():
        d = k["d"]
        art = format_von(k["text"])
        text = "\n".join(x["text"] for x in zerlege(k["text"], "", art)[0]) if k["text"].strip() else ""
        if not text:
            uebergangen["leere Kommentare"] += 1
            continue
        da = k["seite"] in seiten
        bericht["verwaist"] += not da
        stelle, geloest = f(d, "stelle"), f(d, "geloest")
        yield {"id": f"{quelle}:kommentar/{i}", "klasse": "diskussion", "art": "kommentar",
               "titel": "Kommentar zu " + (str(f(seiten[k["seite"]]["zeilen"][0][1]["d"], "titel") or k["seite"]) if da else str(k["seite"] or "unbekannter Seite")),
               "text": (f"Zur Stelle „{stelle}“:\n" if stelle else "") + text, "ort": k["ort"], "zeit": k["stand"] or None,
               "autor": person(f(d, "autor"), f(d, "mail")), "eltern": f"{quelle}:{k['seite']}" if da else None,
               "felder": {"geloest": "ja" if geloest is True or str(geloest).casefold() in ("resolved", "true", "ja") else "nein"} if geloest is not None else {}}


def lies_confluence(ordner, quelle="confluence", felder=None):
    return saetze(ordner, quelle, felder)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    b = {}
    try:
        n = sum(1 for _ in saetze(sys.argv[1], "confluence", None, b))
    except ValueError as e:
        sys.exit(f"FEHLER: {e}")
    zeig = lambda c: ", ".join(f"{k} {v}" for k, v in Counter(c).most_common()) or "keine"
    print(f"Seiten: {b['seiten']}, Kommentare: {b['kommentare']}, Datensätze gesamt: {n}\n\nErkannte Felder:")
    for k in FELDER:
        print(f"  {k}: {zeig(b['erkannt'][k]) if b['erkannt'][k] else '-'}")
    print(f"\nFormate: {zeig(b['formate'])}\nStücke: {zeig(b['arten'])}\nInhalte: {zeig(b['rollen'])}\nMit eigenem Datum: {b['datiert']}"
          f"\nÜbergangen: {zeig(b['uebergangen'])}\nKommentare ohne ihre Seite: {b['verwaist']}")
    print("\nLängste Seiten (Zeichen): " + ", ".join(f"{k} {v}" for k, v in Counter(b["laenge"]).most_common(5)))
    print(f"Seiten mit möglichem Textverlust: {len(b['verlust'])}" + (", z. B. " + zeig(dict(list(b["verlust"].items())[:5])) if b["verlust"] else ""))


if __name__ == "__main__":
    main()
