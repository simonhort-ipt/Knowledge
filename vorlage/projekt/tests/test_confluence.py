"""Zerleger und Confluence-Leser. Alle Inhalte sind erfunden."""
import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "netz"))
import confluence, zerlegen

SEITE = """<ac:structured-macro ac:name="toc"><ac:parameter ac:name="maxLevel">3</ac:parameter></ac:structured-macro>
<p>Einleitung mit <strong>fett</strong>em Wort und <a href="https://x.invalid/a">Verweis</a>.</p>
<h1>Prozess Freigabe</h1><ol><li>Antrag stellen</li><li><p>Prüfen</p><ul><li>Vier Augen</li></ul></li><li>Freigeben</li></ol>
<h1>Verbesserungen</h1><h2>Maßnahmen</h2><table><tbody><tr><th>Was</th><th>Wer</th><th>Datum</th></tr>
<tr><td>Schulung</td><td rowspan="2">Ben Kurz</td><td>12.03.2026</td></tr><tr><td>Tafel</td><td><time datetime="2026-04-01"/></td></tr></tbody></table>
<ac:task-list><ac:task><ac:task-id>7</ac:task-id><ac:task-status>complete</ac:task-status><ac:task-body>Zettel abschaffen</ac:task-body></ac:task>
<ac:task><ac:task-id>8</ac:task-id><ac:task-status>incomplete</ac:task-status><ac:task-body><span>Kosten klären</span></ac:task-body></ac:task></ac:task-list>
<h1>Protokolle</h1><h2>Runde 03.02.2023</h2><p>Kurz gesprochen.</p><h3>Beschlüsse</h3><ul><li>Alpha gilt</li><li>Beta entfällt</li></ul>
<h2>Runde 5. Mai 2026</h2><p>Gamma gilt <ac:structured-macro ac:name="status"><ac:parameter ac:name="title">FERTIG</ac:parameter></ac:structured-macro></p>
<h1>Technik</h1><ac:structured-macro ac:name="code"><ac:plain-text-body><![CDATA[if a < b && c:
  lauf()]]></ac:plain-text-body></ac:structured-macro>
<table><tbody><tr><th>Eigner</th><td>Dana</td></tr><tr><th>Stand</th><td>aktiv</td></tr></tbody></table>
<p>Siehe <ac:link><ri:page ri:content-title="Andere Seite"/></ac:link></p><ac:image><ri:attachment ri:filename="plan.png"/></ac:image>"""


class Zerleger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.st, cls.links = zerlegen.zerlege(SEITE, "Übergabe", stand="2026-06-01")

    def finde(self, text):
        t = [s for s in self.st if text in s["text"]]
        self.assertEqual(len(t), 1, text)
        return t[0]

    def test_prozess_bleibt_zusammen(self):
        s = self.finde("Antrag stellen")
        self.assertEqual(s["text"], "1. Antrag stellen\n2. Prüfen\n  - Vier Augen\n3. Freigeben")
        self.assertEqual((s["rolle"], s["pfad"]), ("prozess", ["Prozess Freigabe"]))

    def test_tabellenzeilen_sind_fuer_sich_verstaendlich(self):
        s = self.finde("Was: Tafel")
        self.assertEqual(s["text"], "Was: Tafel | Wer: Ben Kurz | Datum: 2026-04-01")
        self.assertEqual((s["zeit"], s["rolle"], s["felder"]["wer"]), ("2026-04-01", "massnahme", "Ben Kurz"))
        self.assertIn("Eigner: Dana\nStand: aktiv", self.finde("Eigner")["text"])

    def test_aufgaben_mit_status(self):
        self.assertEqual(self.finde("Zettel")["felder"]["status"], "erledigt")
        self.assertEqual(self.finde("Kosten klären")["felder"]["status"], "offen")

    def test_protokoll_behaelt_eigenes_datum(self):
        s = self.finde("Alpha gilt")
        self.assertEqual((s["zeit"], s["art"], s["rolle"]), ("2023-02-03", "punkt", "entscheidung"))
        self.assertEqual(self.finde("Gamma gilt")["zeit"], "2026-05-05")
        self.assertIn("[Status: FERTIG]", self.finde("Gamma gilt")["text"])
        self.assertIsNone(self.finde("Einleitung")["zeit"])

    def test_kuenftiges_datum_ist_kein_stand(self):
        s = zerlegen.zerlege("<h1>Einführung am 01.01.2027</h1><p>Plan</p>", stand="2026-06-01")[0][0]
        self.assertIsNone(s["zeit"])

    def test_nichts_geht_verloren(self):
        self.assertEqual(zerlegen.verlorene_woerter(SEITE, self.st), [])
        self.assertIn("if a < b && c:\n  lauf()", self.finde("lauf()")["text"])
        self.assertIn("[Datei: plan.png]", self.finde("plan.png")["text"])
        self.assertEqual(self.links, ["Andere Seite"])
        self.assertIn("fettem Wort und Verweis (https://x.invalid/a)", self.finde("Einleitung")["text"])
        self.assertIn("weg", zerlegen.verlorene_woerter("<p>das ist weg</p>", self.st))

    def test_lange_abschnitte_enden_an_saetzen(self):
        text = "<h1>Lang</h1>" + "".join(f"<p>{f'Satz Nummer {i} steht hier. ' * 40}</p>" for i in range(20)) + "<p>" + "Ein Satz. " * 900 + "</p>"
        st = zerlegen.zerlege(text)[0]
        self.assertTrue(all(len(s["text"]) <= zerlegen.GRENZE + 50 and s["text"].endswith(".") for s in st))
        self.assertEqual(sum(s["text"].count("Ein Satz.") for s in st), 900)
        self.assertEqual(len({s["schluessel"] for s in st}), len(st))

    def test_markdown_und_text(self):
        st = zerlegen.zerlege("# Ziel\nText\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n- [ ] offen sein\n\n## Entscheidungen\n- Eins\n- Zwei\n```\n# kein Kopf\n```")[0]
        self.assertEqual([s["text"] for s in st], ["Text", "A: 1 | B: 2", "offen sein", "Eins", "Zwei", "# kein Kopf"])
        st = zerlegen.zerlege("1.1 Zweck\nHier steht es.\n\n1. Erstens\n2. Zweitens")[0]
        self.assertEqual((st[0]["pfad"], st[0]["text"]), (["1.1 Zweck"], "Hier steht es.\n1. Erstens\n2. Zweitens"))


class Leser(unittest.TestCase):
    def lies(self, dateien, **k):
        with tempfile.TemporaryDirectory() as t:
            for name, zeilen in dateien.items():
                (Path(t) / name).write_text("\n".join(json.dumps(z, ensure_ascii=False) for z in zeilen), encoding="utf-8")
            return {s["id"]: s for s in confluence.lies_confluence(Path(t), "wiki", **k)}

    def test_api_format_neuester_snapshot_und_kommentar(self):
        def seite(text, wann):
            return {"id": "10", "type": "page", "title": "Übergabe", "body": {"storage": {"value": text}}, "space": {"key": "WERK"},
                    "version": {"when": wann, "by": {"displayName": "Dana Wolf", "email": "dana@x.invalid"}}, "ancestors": [{"id": "9", "title": "Oben"}]}
        r = self.lies({"b.jsonl": [seite("<h1>Neu</h1><p>neu\u2028hier</p>", "2026-05-01T10:00:00.000+02:00"), {"id": "9", "type": "page", "title": "Oben", "body": {"storage": {"value": "<p>x</p>"}}},
                                   {"id": "77", "type": "comment", "container": {"id": "10"}, "body": {"storage": {"value": "<p>Stimmt <em>so</em></p>"}},
                                    "extensions": {"inlineProperties": {"originalSelection": "neu"}, "resolution": {"status": "open"}}}],
                       "z_alt.jsonl": [seite("<p>alt</p>", "2025-05-01T10:00:00.000+02:00"), {"id": "11", "type": "page", "title": "Nur alt", "body": {"storage": {"value": "<p>bleibt</p>"}}}]})
        self.assertIn("wiki:10#neu", r)
        self.assertFalse(any(s["text"] == "alt" for s in r.values()))
        self.assertIn("wiki:11#anfang", r)                                   # fehlt im neuen Snapshot, bleibt trotzdem
        self.assertEqual(r["wiki:kommentar/77"]["text"], "Zur Stelle „neu“:\nStimmt so")
        self.assertEqual((r["wiki:kommentar/77"]["eltern"], r["wiki:kommentar/77"]["felder"]), ("wiki:10", {"geloest": "nein"}))
        self.assertIn(["wiki:9", "unterseite_von"], r["wiki:10"]["verbindungen"])
        self.assertEqual(r["wiki:10"]["autor"]["mail"], "dana@x.invalid")

    def test_schon_in_abschnitte_geteilt(self):
        z = [{"id": f"10#{i}", "page_id": 10, "page_title": "Übergabe", "heading_path": p, "section_index": i, "text": t, "updated": "2026-05-01"}
             for i, p, t in ((2, "Übergabe > Risiken", "Zettel gehen verloren."), (1, "Übergabe > Ziel", "Nichts geht verloren."))]
        r = self.lies({"a.jsonl": z})
        self.assertEqual(list(r), ["wiki:10", "wiki:10#ziel", "wiki:10#risiken"])
        self.assertEqual(r["wiki:10#risiken"]["titel"], "Übergabe > Risiken")

    def test_zeitangaben(self):
        self.assertEqual(confluence.iso(1767225600000), "2026-01-01T00:00:00+00:00")
        self.assertEqual(confluence.iso("Jan 3, 2026"), "2026-01-03")
        self.assertEqual(confluence.iso("neulich"), "")

    def test_unbekannte_felder_werden_genannt(self):
        z = {"a.jsonl": [{"id": "1", "title": "T", "inhalt_roh": "Hallo Welt"}]}
        with self.assertRaisesRegex(ValueError, "inhalt_roh"):
            self.lies(z)
        self.assertEqual(self.lies(z, felder={"text": "inhalt_roh"})["wiki:1#anfang"]["text"], "Hallo Welt")



class Fussnoten(unittest.TestCase):
    def test_fussnote_steht_an_der_stelle(self):
        st, _ = zerlegen.zerlege("<h1>Plan</h1><table><tr><th>Was</th><th>Wann</th></tr><tr><td>Umschaltung</td><td>1. Oktober<sup>1</sup></td></tr>"
                                 "<tr><td>Fläche</td><td>12 m<sup>2</sup></td></tr></table><h1>Ende</h1><p><sup>1</sup> Verschoben auf Januar.</p>", "S")
        zeile = next(s for s in st if "Umschaltung" in s["text"])
        self.assertIn("Fußnote [1]: Verschoben auf Januar.", zeile["text"])
        self.assertEqual(zeile["felder"]["wann"], "1. Oktober")
        self.assertIn("12 m2", next(s for s in st if "Fläche" in s["text"])["text"])
        self.assertFalse(any(c in s["text"] for s in st for c in "\ue000\ue001"))


class VersionenUndKommentare(unittest.TestCase):
    def test_neueste_version_und_eingebettete_kommentare(self):
        import tempfile
        from confluence import lies_confluence
        def seite(v, wann, text, **k):
            return {"id": "7", "type": "page", "title": "T", "version": {"number": v, "when": wann}, "body": {"storage": {"value": f"<p>{text}</p>"}}, **k}
        alt = seite(2, "2026-04-01T10:00:00Z", "365 Tage gültig")
        neu = seite(3, "2026-05-01T10:00:00Z", "90 Tage gültig", comments=[{"id": "71", "body": {"storage": {"value": "<p>Passt so</p>"}}}])
        for reihe in ((alt, neu), (neu, alt)):
            with tempfile.TemporaryDirectory() as t:
                Path(t, "p.jsonl").write_text("\n".join(json.dumps(x) for x in reihe), encoding="utf-8")
                d = list(lies_confluence(t))
            texte = " ".join(x["text"] for x in d)
            self.assertIn("90 Tage", texte)
            self.assertNotIn("365 Tage", texte)
            self.assertEqual([(x["id"], x["eltern"]) for x in d if x["art"] == "kommentar"], [("confluence:kommentar/71", "confluence:7")])


if __name__ == "__main__":
    unittest.main()
