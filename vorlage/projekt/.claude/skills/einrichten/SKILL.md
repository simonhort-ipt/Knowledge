---
name: einrichten
description: Rohdaten und Testfragen an das Wissensnetz anschließen. Wird von start.py geöffnet.
disable-model-invocation: true
---

Du schließt Rohdaten und Testfragen an dieses Projekt an. Der Assistent `start.py` hat Pfade und Freigaben schon erfasst (`team.json`) und prüft dein Ergebnis danach selbst. PROJEKT ist der Name dieses Ordners, PRUEFSTAND ist `../PROJEKT-pruefstand`.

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
   **Andere lange Texte** wie Notizen: `from zerlegen import zerlege`.
   Mehrere Snapshots derselben Quelle: alle lesen, je ID den neuesten Stand nehmen, nichts verlieren, was in neueren Snapshots fehlt.
   Trag in `team.json` unter `nicht_sichten` rein technische Quellen ein, die niemand wie Text liest, etwa Commits und Builds. Der Eintrag gilt für die ganze Quelle: Enthält sie auch Lesenswertes wie beschriebene Pull Requests, bleibt sie drin.
   `zeit` ist die Entstehung, `geaendert` die letzte Änderung. Kennt eine Quelle nur den Tag, reicht der Tag. Die Reihenfolge ergibt sich dann aus der Lieferung.
2. **Bauen.** `python netz/netz.py baue`, dann `zustand`. Kein Datensatz darf wegen eines Adapterfehlers abgelehnt werden. Zeig dem Nutzer je Quelle Anzahl und Zeitraum und frag, ob das stimmen kann.
3. **Zählskript.** Schreib `PRUEFSTAND/rohbestand.py`. Es liest die Rohdateien der freigegebenen Quellen direkt, ohne Code aus `netz/`, und gibt je Datensatz eine Zeile `quelle:id` aus. Bei Texten, die der Zerleger teilt, zählst du die ganze Datei oder Seite. Trag in `team.json` ein: `"rohbestand_befehl": ["python", "../PROJEKT-pruefstand/rohbestand.py"]`.
4. **Fragen.** Die Fragen des Nutzers liegen in `PRUEFSTAND/eingang/`. Schreib daraus `PRUEFSTAND/alle.jsonl`, eine Frage pro Zeile:
   `{"id": "F01", "sorte": "stand", "frage": "...", "musterantwort": "...", "pflichtfakten": ["PROJ-12", ["12.03.2026", "Mitte März"]], "quellen": ["jira:PROJ-12", ["chat:1", "chat:2"]]}`
   - `sorte`: vorhaben, fakt, verknuepfung, vergleich, bewertung, stand, zaehlung oder nicht_vorhanden.
   - `pflichtfakten`: 1 bis 5 Angaben, ohne die die Antwort falsch wäre, nur aus der Musterantwort. Eine innere Liste sind gleichwertige Schreibweisen.
   - `quellen`: die entscheidenden Belege. Alle müssen in der Antwort belegt sein, bei einer inneren Liste genügt einer. Widersprechen sich alte und neue Quelle, zählt nur die gültige. Zeiger auf Rohdaten übersetzt du mit `python netz/netz.py ids --ort`. Bei Zählungen leer lassen.
   - Fragen ohne Antwort in den Daten: `"beantwortbar": false`, ohne Musterantwort. Gibt es keine, schlag dem Nutzer 3 vor.
   - Fragen zu nicht freigegebenen Quellen lässt du weg und nennst ihre Anzahl.
5. **Durchsehen.** Zeig dem Nutzer nur, was er wirklich entscheiden muss: Fragen ohne gefundene Quelle, mit mehreren möglichen Quellen, mit unklaren Pflichtfakten oder mit einer Musterantwort, der die Daten widersprechen. Höchstens 5 auf einmal, je mit deinem Vorschlag. Danach 5 zufällige unauffällige Fragen mit Pflichtfakten und Quellen als Stichprobe. Ist darin ein Fehler, sieh alle gleichartigen noch einmal durch.
6. **Altes System als Vergleich, freiwillig.** Nur wenn es ein altes Repo gibt und der Nutzer es will: Schreib `PRUEFSTAND/altes_system.py`. Es liest `{"frage": "..."}` von stdin, ruft das alte System auf und schreibt `{"antwort": "...", "quellen": ["quelle:id"], "gefunden": true}`. Trag es als `vergleich_befehl` ein.
7. Kopiere keine Testfragen in den Projektordner. Teile die Fragen nicht auf und committe nicht, das übernimmt der Assistent.

Zum Schluss: "Fertig. Bitte gib /exit ein, dann geht es im Assistenten weiter."
