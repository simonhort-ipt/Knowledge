import json


def lies(ordner):
    for c in json.loads((ordner / "daten.json").read_text(encoding="utf-8")):
        yield {"id": "git:" + c["sha"], "klasse": "massgeblich", "art": "commit", "titel": "Commit " + c["sha"][:7], "text": c["text"],
               "ort": f"git/daten.json#{c['sha'][:7]}", "zeit": c["zeit"], "autor": c["von"], "schluessel": [c["sha"][:7], c["sha"][:12]]}
