import json


def lies(ordner):
    for s in json.loads((ordner / "daten.json").read_text(encoding="utf-8")):
        i, ort = "wiki:" + s["id"], f"wiki/daten.json#{s['id']}"
        yield {"id": i, "klasse": "kuratiert", "art": "seite", "titel": s["titel"], "text": "", "ort": ort, "zeit": s["zeit"], "autor": s["von"],
               "schluessel": [s["url"]]}
        for n, (kopf, text) in enumerate(s["abschnitte"]):
            yield {"id": f"{i}#{n}", "klasse": "kuratiert", "art": "abschnitt", "titel": f"{s['titel']} / {kopf}", "text": text,
                   "ort": f"{ort}/{n}", "zeit": s["zeit"], "autor": s["von"], "eltern": i}
