---
name: fragen-aufbereiten
description: Testfragen in das Format des Prüfstands bringen. Wird von start.py geöffnet.
disable-model-invocation: true
---

Du bringst die Testfragen des Nutzers in das Format des Prüfstands. Die Daten sind schon angeschlossen, daran änderst du nichts. PROJEKT ist der Name dieses Ordners, PRUEFSTAND ist `../PROJEKT-pruefstand`.

Führe den Nutzer in einfacher Sprache und frag nur, was du nicht selbst herausfindest. Nennt der Aufruf einen offenen Punkt, beginne damit.

1. **Aufbereiten.** Die Fragen des Nutzers liegen in `PRUEFSTAND/eingang/`. Schreib daraus `PRUEFSTAND/alle.jsonl`, eine Frage pro Zeile:
   `{"id": "F01", "sorte": "stand", "frage": "...", "musterantwort": "...", "pflichtfakten": ["PROJ-12", ["12.03.2026", "Mitte März"]], "quellen": ["jira:PROJ-12", ["chat:1", "chat:2"]]}`
   - `sorte`: vorhaben, fakt, verknuepfung, vergleich, bewertung, stand, zaehlung oder nicht_vorhanden.
   - `pflichtfakten`: 1 bis 5 Angaben, ohne die die Antwort falsch wäre, nur aus der Musterantwort. Eine innere Liste sind gleichwertige Schreibweisen.
   - `quellen`: die entscheidenden Belege. Alle müssen in der Antwort belegt sein, bei einer inneren Liste genügt einer. Widersprechen sich alte und neue Quelle, zählt nur die gültige. Zeiger auf Rohdaten übersetzt du mit `python netz/netz.py ids --ort`. Bei Zählungen leer lassen.
   - Fragen ohne Antwort in den Daten: `"beantwortbar": false`, ohne Musterantwort. Gibt es keine, schlag dem Nutzer 3 vor.
   - Fragen zu nicht freigegebenen Quellen lässt du weg und nennst ihre Anzahl.
2. **Durchsehen.** Zeig dem Nutzer nur, was er wirklich entscheiden muss: Fragen ohne gefundene Quelle, mit mehreren möglichen Quellen, mit unklaren Pflichtfakten oder mit einer Musterantwort, der die Daten widersprechen. Höchstens 5 auf einmal, je mit deinem Vorschlag. Danach 5 zufällige unauffällige Fragen mit Pflichtfakten und Quellen als Stichprobe. Ist darin ein Fehler, sieh alle gleichartigen noch einmal durch.
3. Prüf das Ergebnis: `python ../PROJEKT-pruefstand/pruefstand.py teilen ../PROJEKT-pruefstand/alle.jsonl --nur-pruefen`.
4. Fällt dir auf, dass Daten falsch oder unvollständig eingelesen sind, sag es dem Nutzer allgemein, ohne eine Frage zu nennen. Behoben wird es später in den Runden. Schreib nichts über die Fragen in den Projektordner und teile sie nicht auf.

Zum Schluss: "Fertig. Bitte gib /exit ein, dann geht es im Assistenten weiter."
