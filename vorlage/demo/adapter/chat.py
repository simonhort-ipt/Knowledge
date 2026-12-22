import json


def lies(ordner):
    for m in json.loads((ordner / "daten.json").read_text(encoding="utf-8")):
        yield {"id": "chat:" + m["id"], "klasse": "diskussion", "art": "nachricht", "titel": "Kanal " + m["kanal"], "text": m["text"],
               "ort": f"chat/daten.json#{m['id']}", "zeit": m["zeit"], "autor": m["von"], "felder": {"kanal": m["kanal"]}}
