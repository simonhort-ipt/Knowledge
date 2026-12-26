---
name: einrichten
description: Rohdaten an das Wissensnetz anschließen. Wird von start.py geöffnet.
disable-model-invocation: true
---

Du schließt Rohdaten an dieses Projekt an. Die Testfragen bereitet danach eine andere Session auf. Du kennst sie nicht und sollst sie nicht kennen: Sonst richtest du die Daten unbewusst nach ihnen aus, und die Messung taugt nichts. Leg Felder so an, wie sie für beliebige Fragen nützlich sind. Der Assistent `start.py` hat Pfade und Freigaben schon erfasst (`team.json`) und prüft dein Ergebnis danach selbst. PROJEKT ist der Name dieses Ordners, PRUEFSTAND ist `../PROJEKT-pruefstand`.

Führe den Nutzer in einfacher Sprache. Sag vor jedem Schritt in einem Satz, was passiert. Frag nur, was du nicht selbst herausfindest, und immer nur eine Sache auf einmal. Prüfe zuerst, was schon erledigt ist, und überspring es. Nennt der Aufruf einen offenen Punkt, beginne damit.

Rohdaten und altes Repo sind nur lesbar. An `rohdaten`, `freigabe` und `gesperrte_orte` in `team.json` änderst du nichts, nicht freigegebene Quellen öffnest du nicht.

1. **Adapter.** Schreib je Quelle aus `freigabe` die Datei `netz/adapter/<quelle>.py` mit `def lies(ordner)`. Das Format steht in `.claude/agents/bauer.md`. Aus dem alten Repo (`altes_repo`) darfst du die Formate ablesen. Achte auf `"behaelter": True` bei Repos, Kanälen und Chats, bei Chats und Kanälen zusätzlich `"fluss": True`, auf stabile IDs, `ort`, `eltern`, `schluessel`, beide Zeiten und Mailadressen.
   **Confluence:** Nutze den fertigen Leser. Führ zuerst `python netz/confluence.py ORDNER` aus. Der Adapter ist dann meist nur:
   ```python
   from confluence import lies_confluence

   def lies(ordner):
       yield from lies_confluence(ordner, "confluence")
   ```
   `"confluence"` ist der Kurzname der Quelle. Falsch erkannte Felder korrigierst du mit `felder={...}`. Prüf Seiten mit möglichem Textverlust und Kommentare ohne Seite einzeln und erklär dem Nutzer, was du gefunden hast. Das Zählskript zählt hier nur Seiten (`quelle:ID`) und Kommentare (`quelle:kommentar/ID`).
   **Womit gerechnet wird, gehört als einzelnes Feld in `felder`**, mit ISO-Zeit oder reiner Zahl: Bei Builds Job, Nummer, Branch, Agent, Ergebnis, Eingang in die Warteschlange, Start, Ende, Wartezeit und Dauer in Minuten. Jede Stufe eines Builds ist ein eigenes Unterteil (`art: "stufe"`, `eltern`: der Build) mit Name und Dauer, jedes Testergebnis ebenso (`art: "testergebnis"`, mit Testname und Ergebnis). Bei Testfällen Release, Status, Verfahren, letzter Lauf und letztes Ergebnis, jeder Testlauf ein Unterteil. Bei Tickets Statuswechsel und Sprintwechsel mit Datum. Commit, Branch und PR eines Builds zusätzlich als `verbindungen`.
   Zeiten aller Quellen in Ortszeit ohne Zone, sonst passen Chat und Build nicht zusammen. Zahlen, die man summiert, dürfen Unterteile nicht erben: im Unterteil auf `null` setzen. Sprint, Testlauf und Testbericht sind `behaelter`. Verbinde jedes Testergebnis mit seinem Testfall, über die Kennung im Testnamen, sonst über den gleichen Titel.
   **Andere lange Texte** wie Notizen: `from zerlegen import zerlege`.
   **Neue Exporte** legt der Nutzer später als weitere Dateien oder Unterordner in denselben Quellordner. Lies deshalb immer rekursiv (`ordner.rglob`) und nie feste Dateinamen, auch im Zählskript. `baue` meldet Dateien, die kein Adapter öffnet: Erklär jede davon.
   Mehrere Snapshots derselben Quelle: alle lesen, je ID den neuesten Stand nehmen, nichts verlieren, was in neueren Snapshots fehlt.
   Trag in `team.json` unter `nicht_sichten` rein technische Quellen ein, die niemand wie Text liest, etwa Commits und Builds. Der Eintrag gilt für die ganze Quelle: Enthält sie auch Lesenswertes wie beschriebene Pull Requests, bleibt sie drin.
   `zeit` ist die Entstehung, `geaendert` die letzte Änderung. Kennt eine Quelle nur den Tag, reicht der Tag. Die Reihenfolge ergibt sich dann aus der Lieferung.
2. **Bauen.** `python netz/netz.py baue`, dann `zustand`. Kein Datensatz darf wegen eines Adapterfehlers abgelehnt werden. Zeig dem Nutzer je Quelle Anzahl und Zeitraum und frag, ob das stimmen kann.
3. **Zählskript.** Schreib `PRUEFSTAND/rohbestand.py`. Es liest die Rohdateien der freigegebenen Quellen direkt, ohne Code aus `netz/`, und gibt je Datensatz eine Zeile `quelle:id` aus. Welche Quellen freigegeben sind und wo sie liegen, liest es bei jedem Lauf aus `team.json` (`freigabe`, `rohdaten`), damit spätere Änderungen ohne neues Skript wirken. Bei Texten, die der Zerleger teilt, zählst du die ganze Datei oder Seite. Trag in `team.json` ein: `"rohbestand_befehl": ["python", "../PROJEKT-pruefstand/rohbestand.py"]`.
4. **Altes System als Vergleich, freiwillig.** Nur wenn es ein altes Repo gibt und der Nutzer es will: Schreib `PRUEFSTAND/altes_system.py`. Es liest `{"frage": "..."}` von stdin, ruft das alte System auf und schreibt `{"antwort": "...", "quellen": ["quelle:id"], "gefunden": true}`. Trag es als `vergleich_befehl` ein.
5. Committe nicht, das übernimmt der Assistent. Formate siehst du dir mit Read, `head`, `grep` oder kleinen Skripten unter `netz/adapter/` an, andere Skripte sind gesperrt. Sag dem Nutzer am Ende, welche Hilfsskripte du dort angelegt hast und dass er sie löschen kann.

Zum Schluss: "Fertig. Bitte gib /exit ein, dann geht es im Assistenten weiter."
