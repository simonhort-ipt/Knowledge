"""Zählt direkt in den Rohdateien, ohne Code aus netz/."""
import json
from pathlib import Path

R = Path(json.loads(Path("team.json").read_text(encoding="utf-8"))["rohdaten"]["jira"]).parent
d = {q: json.loads((R / q / "daten.json").read_text(encoding="utf-8")) for q in ("jira", "wiki", "chat", "git", "treffen")}
for t in d["jira"]:
    print("jira:" + t["key"])
    for k in t["kommentare"]:
        print(f"jira:{t['key']}/{k['id']}")
for s in d["wiki"]:
    print("wiki:" + s["id"])
    for n in range(len(s["abschnitte"])):
        print(f"wiki:{s['id']}#{n}")
for k in {m["kanal"] for m in d["chat"]}:
    print("chat:kanal/" + k)
for m in d["chat"]:
    print("chat:" + m["id"])
for t in d["treffen"]:
    print("treffen:" + t["id"])
    for n in range(len(t["beitraege"])):
        print(f"treffen:{t['id']}/{n}")
for c in d["git"]:
    print("git:" + c["sha"])
