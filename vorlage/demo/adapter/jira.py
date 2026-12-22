import json


def lies(ordner):
    for t in json.loads((ordner / "daten.json").read_text(encoding="utf-8")):
        i, ort = "jira:" + t["key"], f"jira/daten.json#{t['key']}"
        yield {"id": i, "klasse": "massgeblich", "art": "ticket", "titel": t["titel"], "text": t["text"], "ort": ort, "zeit": t["erstellt"],
               "geaendert": t["geaendert"], "autor": t["von"], "projekt": t["key"].split("-")[0], "schluessel": [t["key"]],
               "verbindungen": t["links"], "felder": {"status": t["status"], "team": t["team"], "typ": t["art"]}}
        for k in t["kommentare"]:
            yield {"id": f"{i}/{k['id']}", "klasse": "diskussion", "art": "kommentar", "titel": "Kommentar zu " + t["key"], "text": k["text"],
                   "ort": f"{ort}/{k['id']}", "zeit": k["zeit"], "autor": k["von"], "eltern": i}
