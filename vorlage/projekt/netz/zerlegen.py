"""Zerlegt lange Seiten entlang ihrer Struktur in belegbare Stücke. Versteht Confluence-HTML, Markdown und reinen Text.

Jedes Stück: {"schluessel", "art", "pfad", "text", "zeit", "rolle", "felder", "links"}
  abschnitt      Text unter einer Überschrift, höchstens GRENZE Zeichen, geteilt nur zwischen Absätzen oder Sätzen
  tabellenzeile  "Spalte: Wert | Spalte: Wert", damit jede Zeile für sich verständlich ist
  aufgabe        Einzelne Aufgabe mit Status
  punkt          Einzelne Aufzählung unter Entscheidungen oder Maßnahmen
Prozessschritte bleiben im Abschnitt zusammen, weil ihre Reihenfolge zählt.
"""
import hashlib, re, unicodedata
from html import escape, unescape
from html.parser import HTMLParser

GRENZE = 3000
MONATE = {m: i for i, ms in enumerate(("januar january jan", "februar february feb", "märz march mär mar", "april apr", "mai may", "juni june jun",
                                       "juli july jul", "august aug", "september sept sep", "oktober october okt oct", "november nov", "dezember december dez dec"), 1)
          for m in ms.split()}
ROLLEN = [("entscheidung", r"entscheid|beschl(uss|üsse|ossen)|decision|festlegung"),
          ("massnahme", r"ma(ß|ss)nahme|verbesserung|action|to-?dos?\b|aufgabe|improvement|next steps|nächste schritte"),
          ("prozess", r"prozess|ablauf|vorgehen|workflow|arbeitsschritt|process|procedure|how.?to|anleitung"),
          ("risiko", r"risik|risk|problem|offene (punkte|fragen)|open (issues|points)")]


def eng(s):
    return re.sub(r"[ \t\r\f\v\u00a0]+", " ", s).strip()


def datum(text):
    """Erstes Datum im Text als ISO oder None."""
    kand = []
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        kand.append((m.start(), int(m[1]), int(m[2]), int(m[3])))
    for m in re.finditer(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})\b", text):
        kand.append((m.start(), int(m[3]), int(m[2]), int(m[1])))
    for m in re.finditer(r"\b(\d{1,2})\.?\s+([A-Za-zäÄ]{3,9})\.?,?\s+(\d{4})\b", text):
        if m[2].casefold() in MONATE:
            kand.append((m.start(), int(m[3]), MONATE[m[2].casefold()], int(m[1])))
    for m in re.finditer(r"\b([A-Za-zäÄ]{3,9})\.?\s+(\d{1,2}),\s*(\d{4})\b", text):
        if m[1].casefold() in MONATE:
            kand.append((m.start(), int(m[3]), MONATE[m[1].casefold()], int(m[2])))
    for _, j, mo, t in sorted(kand):
        if 1990 <= j <= 2100 and 1 <= mo <= 12 and 1 <= t <= 31:
            return f"{j:04d}-{mo:02d}-{t:02d}"
    return None


def rolle(text):
    for name, muster in ROLLEN:
        if re.search(muster, text, re.I):
            return name
    return ""


# ---------- Lesen: alles wird zu einer Liste von Blöcken ----------
# ("kopf", stufe, text) ("absatz", text) ("punkt", tiefe, zeichen, text) ("aufgabe", status, text) ("tabelle", zeilen) ("code", text)
class Html(HTMLParser):
    WEG = {"toc", "toc-zone", "children", "pagetree", "recently-updated", "contentbylabel", "blog-posts", "livesearch", "anchor", "profile-picture"}
    BILD = {"drawio", "gliffy", "lucidchart", "plantuml", "view-file", "viewpdf", "viewdoc", "viewxls", "viewppt", "gallery", "mermaid", "chart"}
    BLOCK = {"p", "div", "blockquote", "section", "article", "ac:layout-cell", "ac:rich-text-body", "dd", "dt"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bloecke, self.puffer, self.listen, self.tabellen, self.links = [], [], [], [], []
        self.makros, self.stumm, self.kopf, self.punkt, self.aufgabe, self.adresse, self.param = [], 0, 0, None, None, None, None

    def raus(self):
        """Bisherigen Text als Block ablegen. In Tabellenzellen bleibt er in der Zelle."""
        if self.tabellen and self.tabellen[-1]["zelle"]:
            if self.puffer and self.puffer[-1] != "\n":
                self.puffer.append("\n")
            return
        t = "\n".join(filter(None, map(eng, "".join(self.puffer).split("\n"))))
        self.puffer = []
        if not t:
            return
        if self.kopf:
            self.bloecke.append(("kopf", self.kopf, t.replace("\n", " ")))
        elif self.aufgabe:
            self.bloecke.append(("aufgabe", self.aufgabe["status"], t))
        elif self.punkt:
            self.bloecke.append(("punkt", len(self.listen), self.punkt, t))
            self.punkt = "  "                            # weiterer Absatz im selben Punkt
        else:
            self.bloecke.append(("absatz", t))

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in ("script", "style"):
            self.stumm += 1
        elif tag == "ac:structured-macro":
            name = a.get("ac:name", "")
            self.makros.append(name)
            self.stumm += name in self.WEG
            if name in self.BILD:
                self.puffer.append(f" [Darstellung: {name}] ")
            elif name in ("include", "excerpt-include"):
                self.puffer.append(" [Eingebundene Seite] ")
            elif name in ("info", "note", "warning", "tip", "panel", "decision"):
                self.raus()
                self.puffer.append({"warning": "Warnung: ", "note": "Hinweis: ", "decision": "Entscheidung: "}.get(name, ""))
        elif tag == "ac:parameter":
            self.param = a.get("ac:name", "")
        elif tag == "ac:placeholder" or tag == "ac:task-id":
            self.stumm += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self.raus()
            self.kopf = 0 if self.tabellen and self.tabellen[-1]["zelle"] else int(tag[1])
        elif tag in ("ul", "ol"):
            self.raus()
            self.listen.append([tag, 0])
        elif tag == "li":
            self.raus()
            if self.listen:
                self.listen[-1][1] += 1
            zeichen = f"{self.listen[-1][1]}." if self.listen and self.listen[-1][0] == "ol" else "-"
            if self.tabellen and self.tabellen[-1]["zelle"]:
                self.puffer.append(zeichen + " ")
            else:
                self.punkt = zeichen
        elif tag == "ac:task":
            self.raus()
            self.aufgabe = {"status": "offen"}
        elif tag == "ac:task-status":
            self.param = "task-status"
        elif tag == "table":
            self.raus()
            self.tabellen.append({"zeilen": [], "zelle": False, "alt": self.puffer})
            self.puffer = []
        elif tag == "tr" and self.tabellen:
            self.tabellen[-1]["zeilen"].append([])
        elif tag in ("td", "th") and self.tabellen:
            self.tabellen[-1]["zelle"], self.puffer = True, []
            self.tabellen[-1]["art"] = (tag, a)
        elif tag == "sup":
            self.puffer.append("\ue000")
        elif tag == "br":
            self.puffer.append("\n")
        elif tag == "a":
            self.adresse = a.get("href", "")
        elif tag == "time":
            self.puffer.append(a.get("datetime", ""))
        elif tag in ("img", "ac:image"):
            self.puffer.append(f" [Bild{': ' + a['alt'] if a.get('alt') else ''}] ")
        elif tag == "ri:attachment":
            self.puffer.append(f" [Datei: {a.get('ri:filename', '?')}] ")
        elif tag == "ri:page" and a.get("ri:content-title"):
            self.links.append(a["ri:content-title"])
            self.puffer.append(f" [Seite: {a['ri:content-title']}] ")
        elif tag in self.BLOCK:
            self.raus()

    def handle_endtag(self, tag):
        if tag in ("script", "style", "ac:placeholder", "ac:task-id"):
            self.stumm = max(0, self.stumm - 1)
        elif tag == "sup":
            self.puffer.append("\ue001")
        elif tag == "ac:structured-macro" and self.makros:
            self.stumm = max(0, self.stumm - (self.makros.pop() in self.WEG))
        elif tag in ("ac:parameter", "ac:task-status"):
            self.param = None
        elif re.fullmatch(r"h[1-6]", tag):
            self.raus()
            self.kopf = 0
        elif tag == "ac:task":
            self.raus()
            self.aufgabe = None
        elif tag == "li":
            self.raus()
            self.punkt = None
        elif tag in ("ul", "ol"):
            self.raus()
            if self.listen:
                self.listen.pop()
        elif tag in ("td", "th") and self.tabellen and self.tabellen[-1]["zelle"]:
            t = self.tabellen[-1]
            text = " / ".join(filter(None, map(eng, "".join(self.puffer).split("\n"))))
            if not t["zeilen"]:
                t["zeilen"].append([])
            art, a = t["art"]
            zahl = lambda k: int(a[k]) if str(a.get(k, "")).isdigit() else 1
            t["zeilen"][-1].append((text, art == "th", min(zahl("colspan"), 50), min(zahl("rowspan"), 500)))
            t["zelle"], self.puffer = False, []
        elif tag == "table" and self.tabellen:
            t = self.tabellen.pop()
            self.puffer = t["alt"]
            zeilen = gitter(t["zeilen"])
            if self.tabellen and self.tabellen[-1]["zelle"]:    # Tabelle in einer Zelle
                self.puffer.append("; ".join(", ".join(x for x, _ in z if x) for z in zeilen))
            else:
                self.raus()
                self.bloecke.append(("tabelle", zeilen))
        elif tag == "a" and self.adresse:
            if self.adresse.startswith("http") and self.adresse not in "".join(self.puffer[-1:]):
                self.puffer.append(f" ({self.adresse}) ")
            self.adresse = None
        elif tag in ("ac:plain-text-body", "pre"):
            t, self.puffer = "".join(self.puffer).strip("\n"), []
            if t.strip():
                self.bloecke.append(("code", t))
        elif tag in self.BLOCK:
            self.raus()

    def handle_data(self, d):
        if self.param is not None:
            if self.param == "task-status" and self.aufgabe:
                self.aufgabe["status"] = "erledigt" if d.strip() == "complete" else "offen"
            elif self.param == "title" and self.makros and not self.stumm:
                self.puffer.append(f" [Status: {eng(d)}] " if self.makros[-1] == "status" else eng(d) + "\n")
        elif not self.stumm:
            roh = self.makros and self.makros[-1] in ("code", "noformat")
            self.puffer.append(d if roh else re.sub(r"\s+", " ", d))


def gitter(roh):
    """Löst verbundene Zellen auf: Der Wert gilt für jede überdeckte Zelle."""
    aus, offen = [], {}
    for z in roh:
        zeile, s, zellen = [], 0, list(z)
        while zellen or any(k >= s for k in offen):
            if s in offen:
                text, th, rest = offen[s]
                zeile.append((text, th))
                offen[s] = (text, th, rest - 1)
                if rest <= 1:
                    del offen[s]
                s += 1
            elif zellen:
                text, th, breit, hoch = zellen.pop(0)
                for _ in range(breit):
                    zeile.append((text, th))
                    if hoch > 1:
                        offen[s] = (text, th, hoch - 1)
                    s += 1
            else:
                zeile.append(("", False))
                s += 1
        if zeile:
            aus.append(zeile)
    return aus


def lies_html(text):
    text = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: escape(m[1]), text, flags=re.S)
    p = Html()
    p.feed(text)
    p.close()
    p.raus()
    return p.bloecke, p.links


def lies_markdown(text):
    bloecke, absatz, zeilen, i = [], [], text.replace("\r\n", "\n").split("\n"), 0

    def raus():
        if absatz:
            bloecke.append(("absatz", "\n".join(absatz)))
            absatz.clear()
    zellen = lambda z: [eng(x.replace("\\|", "|")) for x in re.split(r"(?<!\\)\|", z.strip().strip("|"))]
    while i < len(zeilen):
        z = zeilen[i]
        if re.match(r"\s*(```|~~~)", z):
            raus()
            ende, code = z.strip()[:3], []
            i += 1
            while i < len(zeilen) and not zeilen[i].strip().startswith(ende):
                code.append(zeilen[i])
                i += 1
            bloecke.append(("code", "\n".join(code)))
        elif m := re.match(r"(#{1,6})\s+(.+?)\s*#*$", z):
            raus()
            bloecke.append(("kopf", len(m[1]), eng(re.sub(r"[*_`]", "", m[2]))))
        elif i + 1 < len(zeilen) and "|" in z and re.fullmatch(r"\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*", zeilen[i + 1]):
            raus()
            tab = [[(x, True) for x in zellen(z)]]
            i += 2
            while i < len(zeilen) and "|" in zeilen[i]:
                tab.append([(x, False) for x in zellen(zeilen[i])])
                i += 1
            bloecke.append(("tabelle", tab))
            continue
        elif m := re.match(r"(\s*)[-*+]\s+\[([ xX])\]\s+(.+)", z):
            raus()
            bloecke.append(("aufgabe", "offen" if m[2] == " " else "erledigt", eng(m[3])))
        elif m := re.match(r"(\s*)([-*+]|\d+[.)])\s+(.+)", z):
            raus()
            bloecke.append(("punkt", len(m[1].expandtabs(4)) // 2 + 1, m[2].replace(")", ".") if m[2][0].isdigit() else "-", eng(m[3])))
        elif not z.strip():
            raus()
        else:
            absatz.append(eng(z))
        i += 1
    raus()
    return bloecke, []


def lies_text(text):
    """Reiner Text: nur mehrstufig nummerierte Zeilen gelten als Überschrift, alles andere wäre geraten."""
    zeilen = []
    for z in text.replace("\r\n", "\n").split("\n"):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)+)\.?\s+(\S.{0,90}?)\s*", z)
        zeilen.append(f"\n{'#' * min(6, m[1].count('.') + 1)} {m[1]} {m[2]}\n" if m and not re.search(r"[.;,:]$", m[2]) else re.sub(r"^#", " #", z))
    return lies_markdown("\n".join(zeilen))


def format_von(text):
    if re.search(r"<(p|h[1-6]|table|div|ul|ol|br|ac:[a-z-]+|span|strong)\b[^>]*>", text, re.I):
        return "html"
    if re.search(r"^#{1,6}\s+\S|^\s*\|?\s*:?-{3,}:?\s*\||^```", text, re.M):
        return "markdown"
    return "text"


# ---------- Schneiden ----------
def teile_lang(text):
    """Zu langer Block: an Satzenden trennen, notfalls an Leerzeichen."""
    while len(text) > GRENZE:
        fenster = text[:GRENZE]
        schnitt = max((m.end() for m in re.finditer(r"[.!?]\s|\n", fenster)), default=0)
        if schnitt < GRENZE // 3:
            schnitt = fenster.rfind(" ") + 1 or GRENZE
        yield text[:schnitt].rstrip()
        text = text[schnitt:].lstrip()
    if text.strip():
        yield text.rstrip()


def slug(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s.casefold().replace("ß", "ss")) if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s if len(s) <= 40 else s[:32] + "-" + hashlib.sha256(s.encode()).hexdigest()[:6]


def zeilen_von(tab):
    """Tabelle zu verständlichen Zeilen. Gibt (Spalten, [(Text, Felder)]) oder None bei reinen Layout-Tabellen."""
    tab = [z for z in tab if any(x for x, _ in z)]
    if not tab:
        return [], []
    breite = max(map(len, tab))
    if breite == 1 or (len(tab) == 1 and not any(th for _, th in tab[0])):
        return None
    if not all(th for _, th in tab[0]) and all(z[0][1] and not any(th for _, th in z[1:]) for z in tab):    # Köpfe links: Steckbrief
        return [], [(" | ".join(f"{z[0][0]}: {x}" for x, _ in z[1:] if x) or z[0][0], {z[0][0]: z[1][0]} if len(z) > 1 else {}) for z in tab]
    koepfe = [x or f"Spalte {n}" for n, (x, _) in enumerate(tab[0], 1)]
    koepfe += [f"Spalte {n}" for n in range(len(koepfe) + 1, breite + 1)]
    aus = []
    for z in tab[1:]:
        paare = [(k, x) for k, (x, _) in zip(koepfe, z) if x]
        if len({x for _, x in paare}) == 1 and len(paare) > 1:
            aus.append((paare[0][1], {}))              # Zwischenüberschrift über die ganze Breite
        elif paare:
            aus.append((" | ".join(f"{k}: {x}" for k, x in paare), dict(paare)))
    return koepfe, aus


def zerlege(text, seite="", art=None, pfad=(), stand=None):
    """stand: letzte Änderung der Seite. Ein Datum in einer Überschrift gilt nur, wenn es nicht danach liegt."""
    art = art or format_von(text)
    bloecke, links = {"html": lies_html, "markdown": lies_markdown, "text": lies_text}[art](text)
    stufen, stuecke, zaehler, inhalt = [], [], {}, []
    gueltig = lambda d: d if d and (not stand or d <= str(stand)[:10]) else None
    seitendatum = gueltig(datum(seite))

    def ort():
        return [*pfad, *(t for _, t in stufen)]

    def zeit():
        return next((d for d in (gueltig(datum(t)) for _, t in reversed(stufen)) if d), None) or seitendatum

    def stueck(art_, text_, zeit_=None, **felder):
        o = ort()
        basis = "/".join(map(slug, o)) or "anfang"
        if len(basis) > 120:
            basis = basis[:100] + "-" + hashlib.sha256(basis.encode()).hexdigest()[:8]
        k = {"abschnitt": "", "tabellenzeile": "z", "aufgabe": "a", "punkt": "p"}[art_]
        n = zaehler[basis, k] = zaehler.get((basis, k), 0) + 1
        stuecke.append({"schluessel": basis + (f"/{k}{n}" if k else f"/{n}" if n > 1 else ""), "art": art_, "pfad": o, "text": text_,
                        "zeit": zeit_ or zeit(), "rolle": rolle(" ".join([*o[-2:], *felder.pop("_koepfe", [])])), "felder": felder})

    def raus():
        gruppe, laenge = [], 0
        for t in inhalt:
            if gruppe and laenge + len(t) > GRENZE:
                stueck("abschnitt", "\n".join(gruppe))
                gruppe, laenge = [], 0
            gruppe.append(t)
            laenge += len(t) + 1
        if gruppe:
            stueck("abschnitt", "\n".join(gruppe))
        inhalt.clear()

    for i, b in enumerate(bloecke):
        if b[0] == "kopf":
            raus()
            while stufen and stufen[-1][0] >= b[1]:
                stufen.pop()
            stufen.append((b[1], b[2]))
            if i + 1 == len(bloecke) or bloecke[i + 1][0] == "kopf" and bloecke[i + 1][1] <= b[1]:
                inhalt.append(b[2])                     # Überschrift ohne Inhalt: selbst eine Aussage, nicht verlieren
        elif b[0] in ("absatz", "code"):
            inhalt.extend(teile_lang(b[1]))
        elif b[0] == "punkt":
            if b[2] == "-" and b[1] == 1 and rolle(" ".join(ort()[-2:])) in ("entscheidung", "massnahme"):
                raus()
                for t in teile_lang(b[3]):
                    stueck("punkt", t, gueltig(datum(t)))
            else:
                inhalt.extend(teile_lang("  " * (b[1] - 1) + f"{b[2]} {b[3]}" if b[2].strip() else "  " * b[1] + b[3]))
        elif b[0] == "aufgabe":
            raus()
            stueck("aufgabe", b[2], status=b[1])
        elif b[0] == "tabelle":
            z = zeilen_von(b[1])
            if z is None:
                inhalt.extend(t for zeile in b[1] for x, _ in zeile if x for t in teile_lang(x))
                continue
            koepfe, zeilen = z
            if koepfe and not zeilen:
                inhalt.append(" | ".join(koepfe))
            if not koepfe:
                inhalt.extend(t for zeile, _ in zeilen for t in teile_lang(zeile))
                continue
            raus()
            for t, f in zeilen:
                wann = next((gueltig(datum(v)) for k, v in f.items() if re.search(r"^(datum|date|wann|am)\b", k, re.I)), None)
                felder = {k.casefold()[:40]: v for k, v in f.items() if len(v) <= 100}
                for teil in teile_lang(t):
                    stueck("tabellenzeile", teil, wann, _koepfe=koepfe, **{k: v for k, v in felder.items() if k not in ("art_", "text_", "zeit_", "_koepfe")})
    raus()
    fussnoten(stuecke)
    return stuecke, links


def fussnoten(stuecke):
    """Hängt den Text einer Fußnote an jede Stelle, die auf sie verweist. Sonst liest man "1. Oktober" und übersieht "1 Verschoben"."""
    noten = {}
    for s in stuecke:
        for z in s["text"].split("\n"):
            m = re.match(r"\s*(?:-\s+)?\ue000([^\ue001]{1,4})\ue001\s*(.{3,})", z)
            if m:
                noten.setdefault(m[1].strip(), re.sub("[\ue000\ue001]", "", m[2]))
    ersatz = lambda t, mit: re.sub("\ue000([^\ue001]*)\ue001?", lambda m: (mit.format(m[1].strip()) if m[1].strip() in noten else m[1]), t).replace("\ue001", "")
    for s in stuecke:
        verweise = dict.fromkeys(x.strip() for x in re.findall("(?<=[^\\s\ue001])\\s?\ue000([^\ue001]{1,4})\ue001", s["text"]) if x.strip() in noten)
        s["text"] = ersatz(s["text"], " [{}]")
        s["text"] += "".join(f"\nFußnote [{x}]: {noten[x]}" for x in verweise if noten[x] not in s["text"])
        s["pfad"] = [ersatz(p, "") for p in s["pfad"]]
        s["felder"] = {ersatz(k, ""): ersatz(v, "") if isinstance(v, str) else v for k, v in s["felder"].items()}


def verlorene_woerter(text, stuecke, art=None):
    """Unabhängige Gegenprobe: Welche Wörter der Seite fehlen in allen Stücken?"""
    if (art or format_von(text)) == "html":
        text = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: escape(m[1]), text, flags=re.S)
        text = re.sub(r"<(ac:parameter|ac:task-id|ac:task-status|ac:placeholder|script|style)\b.*?</\1>", " ", text, flags=re.S)
        text = unescape(re.sub(r"</?(b|i|u|em|strong|span|sub|sup|code|a|s)\b[^>]*>", "", re.sub(r"<(?!/?(b|i|u|em|strong|span|sub|sup|code|a|s)\b)[^>]+>", " ", text)))
    da = set(re.findall(r"\w{3,}", " ".join(s["text"] + " " + " ".join(s["pfad"]) for s in stuecke).casefold()))
    return [w for w in dict.fromkeys(re.findall(r"\w{3,}", text.casefold())) if w not in da]
