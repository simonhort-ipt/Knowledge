import json


def lies(ordner):
    for t in json.loads((ordner / "daten.json").read_text(encoding="utf-8")):
        i, ort = "treffen:" + t["id"], f"treffen/daten.json#{t['id']}"
        yield {"id": i, "klasse": "massgeblich", "art": "treffen", "titel": t["titel"], "text": "", "ort": ort, "zeit": t["zeit"], "beteiligte": t["teilnehmer"]}
        for n, (wer, text) in enumerate(t["beitraege"]):
            yield {"id": f"{i}/{n}", "klasse": "abgeleitet", "art": "transkript", "titel": t["titel"], "text": text, "ort": f"{ort}/{n}",
                   "zeit": t["zeit"], "autor": wer, "eltern": i}
