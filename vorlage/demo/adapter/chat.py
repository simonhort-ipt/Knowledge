import json


def lies(ordner):
    daten = json.loads((ordner / "daten.json").read_text(encoding="utf-8"))
    for kanal in sorted({m["kanal"] for m in daten}):
        yield {"id": "chat:kanal/" + kanal, "klasse": "massgeblich", "art": "kanal", "titel": "Kanal " + kanal, "text": "",
               "ort": "chat/daten.json", "behaelter": True, "fluss": True}
    for m in daten:
        yield {"id": "chat:" + m["id"], "klasse": "diskussion", "art": "nachricht", "titel": "Kanal " + m["kanal"], "text": m["text"],
               "ort": f"chat/daten.json#{m['id']}", "zeit": m["zeit"], "autor": m["von"], "eltern": "chat:kanal/" + m["kanal"], "felder": {"kanal": m["kanal"]}}
