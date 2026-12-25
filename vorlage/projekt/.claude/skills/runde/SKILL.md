---
name: runde
description: Nächsten Schritt der Verbesserungsrunde ausführen. Nur in der Architekten-Session.
disable-model-invocation: false
---

Lies zuerst `wissen/STATUS.md` und `wissen/MESSUNG.md`. Fehlen sie, ist es der allererste Start: Leg STATUS.md an mit Runde, Schritt, "wartet auf", letzter Auftrag, wer zuletzt dran war (`bauer` oder `entdecker`), Entscheidungen und "Für den Nutzer". Beginne mit Schritt 1.

Lies auch `wissen/NUTZER.md`, falls vorhanden: Dort trägt der Assistent Aufträge des Nutzers ein, je Zeile mit Zeitpunkt. Neue gehen vor. Notiere in STATUS.md, bis zu welchem Zeitpunkt du sie erledigt hast.

Steht in STATUS.md, dass du auf eine Session wartest, prüfe, ob das Ergebnis als Datei vorliegt:
- Ergebnis da: weiter mit dem nächsten Schritt.
- Noch nicht da: nichts doppelt beauftragen. Beende den Zug.
- Direkt nach dem Start fehlt eine Session noch: kurz warten und einmal erneut mit ListAgents prüfen.
- Session laut ListAgents dauerhaft nicht da: dem Nutzer sagen, welche er neu starten muss, mit genauem Weg: Strg+Umschalt+P, „Tasks: Run Task“, „Agent: NAME“.

Schritte einer Runde. Trage jeden in STATUS.md ein, bevor du die Nachricht sendest:
1. `pruefer`: bei der allerersten Runde Bestand prüfen, Ausgangswert messen und annehmen.
2. `analyst`: zuletzt angenommene Runde analysieren oder, wenn die Fragen gelöst sind, die Vernetzung. Ergebnis nach `wissen/luecken.md`.
3. Eine Lücke auswählen, `wissen/auftraege/NNN.md` schreiben und `bauer` oder `entdecker` beauftragen. Sind beide sinnvoll, ist dran, wer zuletzt nicht dran war. War noch niemand dran, beginnt, wessen Lücke mehr Punkte kostet.
4. Nach dem Bericht: `pruefer` misst die neue Runde, bei Änderungen am Einlesen vorher den Bestand.
5. Urteil aus MESSUNG.md anwenden, Entscheidung in STATUS.md begründen und eine Zeile in `wissen/LEHREN.md` ergänzen: Auftrag, Wirkung, behalten oder verworfen, warum. Die Runde ist fertig.

Fasse am Ende der Runde für den Nutzer in höchstens fünf Zeilen zusammen: Quote und Vernetzung vorher und nachher, was gebaut wurde, Entscheidung, nächste Lücke.

Läuft gerade ein `/loop`, beginne danach die nächste Runde. Sonst warte auf den Nutzer und sag ihm, was er jetzt tun kann: "Tippe weiter für die nächste Runde. Für den Dauerbetrieb, frühestens nach zwei Runden: /loop /runde". Bei einer Stopp-Bedingung beendest du den Loop und sagst, welche es ist.
