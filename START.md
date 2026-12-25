# Werkstatt für das Wissensnetz

Ein neues, eigenes Projekt. Dein altes Repo und die Rohdaten werden nur gelesen, nie verändert.

## Vorbereiten auf dem Arbeitsrechner

1. **Laden:** Auf https://github.com/simonhort-ipt/Knowledge auf **Code**, dann **Download ZIP**. Entpacken, unter Windows am besten nach `C:\werkstatt`, nicht in OneDrive. Ein GitHub-Konto brauchst du nicht.
2. **Installieren,** falls es fehlt: Python ab 3.10 (Haken bei „Add to PATH“), Git, VS Code und [Claude Code als Kommandozeile](https://code.claude.com/docs/en/setup).
3. **Anmelden:** im Terminal `claude` starten und mit dem Konto deines Arbeitgebers anmelden, danach `/exit`.
4. **Freigabe klären:** Welche Quellen darf Claude lesen? Chats, Mails, Termine, Transkripte und Notizen nur mit Zustimmung von IT und Datenschutz.
5. Terminal in diesem Ordner öffnen und loslegen.

Hakt etwas, hilft [HILFE.md](HILFE.md). Oder du startest hier `claude` und schilderst das Problem.

## Loslegen

```
python start.py
```

Der Assistent führt dich durch alles. Beim ersten Mal am besten mit den künstlichen Daten, danach ein zweites Mal mit deinen eigenen und einem anderen Projektordner.

**Mit deinen eigenen Daten reichen zwei Pfade:**

```
python start.py PROJEKTORDNER --daten ORDNER_MIT_DATEN --fragen DATEI_ODER_ORDNER
```

`PROJEKTORDNER` ist ein neuer Ordner, den der Assistent anlegt, etwa `C:\netz`. Er darf nicht der Ordner der Demo sein. Am besten hat jede Quelle einen eigenen Unterordner. Die Fragen dürfen nicht im Datenordner liegen. Entscheiden musst du dann nur noch: Welche Quellen darf Claude lesen, und stimmen die aufbereiteten Fragen?

| Schritt | Was du tust | Was im Hintergrund passiert |
|---|---|---|
| 1 Voraussetzungen | nichts | Python, Git und Claude Code werden geprüft |
| 2 Projekt | Ordner wählen | Neues, eigenes Projekt wird angelegt |
| 3 Daten | Pfade zu den Datenordnern nennen, je Quelle freigeben | Nicht freigegebene Quellen werden für alle gesperrt |
| 4 Fragen | Pfad zu den Fragen nennen | Kopie kommt in einen geschützten Ordner, das Original wird für die Agenten gesperrt |
| 5 Anschließen | Rückfragen von Claude beantworten, `/exit`. Danach in einer zweiten Session Fragen durchsehen, `/exit` | Die erste Session schließt die Daten an und kann die Fragen nicht lesen. Die zweite bereitet die Fragen auf und kann am Netz nichts ändern. Danach wird ein Viertel zufällig geheim |
| 6 Prüfen | nichts | Jede Sperre wird ausprobiert, eine Probefrage läuft |

Dann in VS Code **Strg+Umschalt+B** (Mac: Cmd+Umschalt+B). Die fünf Agenten öffnen sich und die erste Runde beginnt. Dauerbetrieb startest du beim Architekten mit `/loop /runde`, am besten nach zwei begleiteten Runden.

Abgebrochen? Derselbe Befehl mit dem Projektordner macht an der offenen Stelle weiter: `python start.py PROJEKTORDNER`

Das neue Projekt liegt **außerhalb** dieses Repos und ist nicht mit GitHub verbunden. Rohdaten, Testfragen und das gebaute Netz bleiben auf deinem Rechner. Was die Agenten lesen, verarbeitet Claude, deshalb die Freigabe je Quelle.

**Nötig sind** Python ab 3.10, Git, VS Code und Claude Code als Kommandozeile (Windows ab 2.1.234, sonst ab 2.1.224). Das VS-Code-Plugin allein bringt den Befehl `claude` nicht mit.

Sind deine eigenen Fragen gelöst, meldet das der Prüfstand. Dann den Task **Neue Fragen erzeugen** ausführen und dem Architekten sagen: "Neues Fragenpaket, bitte ohne Codeänderung messen und annehmen."

## So wächst das Netz
- **Themen und Vorhaben sind das Rückgrat.** Projekte, Initiativen und Verbesserungen stecken oft nur in Chats, Seiten und Meetings. Der Entdecker liest sich reihum durch alle Quellen, findet sie samt ihren wechselnden Namen und belegt jedes Thema mit wörtlichen Stellen. Der Code prüft das und verbindet alles, was dazugehört. Tickets sind eine Quelle unter vielen.
- **Lange Seiten** werden an Überschriften geteilt. Tabellenzeilen, Aufgaben und einzelne Entscheidungen sind für sich auffindbar und behalten ihren Pfad auf der Seite. Prozessschritte bleiben zusammen. Protokolle bekommen das Datum aus ihrer Überschrift.
- **Gespräche:** Chatnachrichten werden zu Gesprächen gebündelt, weil einzelne Nachrichten wenig sagen.
- **Feste Verbindungen** kommen aus den Rohdaten: Kennungen, Adressen, Commits, Felder, Mailadressen. Jede trägt ihre Begründung.
- **Verlauf:** Chats und Transkripte werden mit den Nachrichten davor und danach gelesen.
- **Vermutungen** entstehen aus gemeinsamen seltenen Wörtern. Sie helfen beim Suchen, gelten aber nie als Beleg. Findet der Analyst eine verlässliche Regel, werden daraus feste Verbindungen.
- Gefragt wird ein Treffer, mitgefunden werden seine Nachbarn.
- Nicht alles gehört zusammen. Ziel ist nicht 100 % vernetzt, sondern: Was zusammengehört, ist verbunden.

## Wo du hinschaust
| Datei | Inhalt |
|---|---|
| `wissen/STATUS.md` | Was gerade läuft und warum |
| `wissen/MESSUNG.md` | Quote, falsche Sicherheit, Zeit und Kosten je Runde |
| `wissen/NETZ.md` | Was verbunden ist und was noch nicht |
| `wissen/entdeckungen.md` | Welche Vorhaben der Entdecker gefunden hat |
| `wissen/BESTAND.md` | Was aus den Rohdaten im Netz fehlt |
| `wissen/LEHREN.md` | Was versucht wurde und was es gebracht hat |

`wissen/` liegt bewusst nicht im Git, sonst ließen sich Änderungen nicht sauber zurücknehmen.

## Was eine richtige Antwort ist
Alle Pflichtfakten stimmen, jede entscheidende Quelle ist belegt und jedes Zitat steht wörtlich in einem Datensatz, der dafür geöffnet wurde. Zahlen müssen aus dem Zählwerkzeug stammen. Deine Fragen werden je Runde zweimal gestellt, das schlechtere Ergebnis zählt.

Bei falschen Antworten zeigt `MESSUNG.md`, wo die entscheidende Quelle verloren ging: nicht gefunden, nicht geöffnet, nicht belegt oder trotz Beleg falsch.

## Schalter in `team.json`
- `nicht_sichten`: Quellen, die der Entdecker nicht wie Text liest, etwa Commits und Builds.
- `sichten_pro_auftrag`: Wie viele Stücke zu je rund 12.000 Zeichen er pro Auftrag liest. Mehr geht schneller, kostet mehr.
- `freigabe`: Nur diese Quellen kommen ins Netz und dürfen von den Sessions gelesen werden.
- `folgerung_pruefen`: Ein zweiter Claude-Aufruf prüft, ob die Aussage wirklich aus dem Zitat folgt. Kostet mehr, daher zuerst aus.
- `hoechstens_fragen_pro_runde`: Sparmodus. Bei 0 werden jede Runde alle Fragen gemessen. Bei z. B. 15 nur offene und schwankende Fragen und eine Zufallsauswahl der gelösten, alle paar Runden (`holdout_alle`) trotzdem alle.
- `wiederholungen`, `parallel`, `breite_pro_runde`, `paket_groesse`: Kosten und Gründlichkeit.

**Was das verbraucht:** Im Probelauf kostete eine Antwort rund 40.000 Tokens, ein Auftrag für den Bauer, Analysten oder Entdecker je 200.000 bis 230.000. Eine volle Runde mit 30 Fragen, zweimal gestellt, liegt damit grob bei 3 Mio. Tokens, mit Sparmodus 15 bei etwa der Hälfte. Vorab schätzen, im Terminal des Projektordners: `python ../NAME-pruefstand/pruefstand.py runde --nur-schaetzen`. `NAME` ist der Name deines Projektordners, bei `C:\netz` also `../netz-pruefstand/...`.

## Grenzen
- Der Code prüft, ob ein Zitat echt ist und gelesen wurde. Ob die Aussage daraus folgt, prüft er nur mit eingeschaltetem `folgerung_pruefen`, und auch das ist ein Modellurteil.
- Jede Rolle hat eine Erlaubnisliste für Dateien und Shell-Befehle. Was nicht daraufsteht, ist gesperrt, auch Internet und Konnektoren. Erlaubtes läuft ohne Rückfrage.
- Python-Code des Bauers läuft beim Testen und Messen mit einer Lesesperre (`.claude/sperre`). Beides schützt vor Versehen und Abkürzungen, ersetzt aber keine Zugriffsrechte des Betriebssystems.
- Fragensteller, Gegenprüfer, Analyst und Entdecker lesen Rohdaten freigegebener Quellen direkt. Eine spätere Pseudonymisierung in `ausgabe()` von `netz.py` deckt sie nicht ab.
- Der Loop endet nach sieben Tagen. Rechner und Terminals müssen anbleiben. Pausiert der Nachrichtenaustausch, in der Session "weiter" tippen.
