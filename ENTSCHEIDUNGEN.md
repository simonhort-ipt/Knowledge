# Entscheidungen und Erfahrungen

Warum das Werkzeug so ist, wie es ist. Bitte lesen, bevor du etwas umbaust. Stand: 25.12.2026.

## Ziel
Steckt eine Antwort in den Daten, soll das System sie verlässlich finden und belegen. Steckt sie nicht drin, soll es das sagen. Tickets sind dabei nicht das Zentrum: Ganze Vorhaben stehen nur in Chats, Wiki und Meetings.

## Entscheidungen

| Entscheidung | Grund |
|---|---|
| Messung ist ein festes Skript | Agenten können sich nicht schönrechnen |
| Jede Frage zweimal, das schlechtere Ergebnis zählt | Nur was jedes Mal klappt, ist verlässlich |
| Volle Punkte nur mit richtigen Fakten, entscheidender Quelle und wörtlichem, geöffnetem Zitat | Sonst gilt eine richtige Aussage mit veralteter Quelle als gelöst |
| Ein Viertel der Fragen ist geheim | Zeigt, ob das System besser wird oder auswendig lernt |
| Wer die Daten anschließt, sieht die Fragen nicht | Im Probelauf hatte dieselbe Session für eine Testfrage eigens ein passendes Feld angelegt |
| Zahlen nur aus dem Zählwerkzeug | Selbst gezählte Werte schwanken |
| Ein Auftrag je Runde, Zurücknehmen per `git revert` | Sonst weiß man nicht, was geholfen hat |
| Austausch über Dateien, Nachrichten nur als Anstoß | Übersteht Abstürze, und du kannst mitlesen |
| Themen brauchen zwei wörtliche Belege aus verschiedenen Stellen | Der Entdecker soll nichts erfinden |
| Vermutete Verbindungen helfen beim Suchen, zählen nie als Beleg | Falsche Verbindungen verschlechtern Antworten |
| Erlaubnisliste je Rolle statt Verbotsliste | Die Verbotsliste ließ sich über die Shell umgehen |
| Vor dem Messen wird geprüft, ob der Wächter wirklich lief | Vorgaben einer Firma können Hooks abschalten, ohne dass man es merkt |
| `wissen/` nicht im Git | Messdateien hätten das Zurücknehmen blockiert |

## Verworfen
- **Graphdatenbank:** Eine Verbindungstabelle in SQLite reicht.
- **Vektorsuche:** Erst, wenn mindestens zwei Fehler belegbar daran liegen, dass Wörter nicht übereinstimmen.
- **Alles mit allem verbinden:** Ziel ist, dass Zusammengehöriges verbunden ist.
- **Zweiter Modellaufruf „folgt die Aussage aus dem Zitat?“ als Standard:** eingebaut, aber aus (`folgerung_pruefen`), weil er jede Antwort verteuert.

## Was gemessen wurde
Alles mit **künstlichen Daten**. Auf echten Daten kann es deutlich anders aussehen.

- **Große künstliche Firma, 172.769 Datensätze, 40 Fragen, je zweimal:** 87,5 % nach dem schlechteren Ergebnis, 32 Fragen beide Male vollständig richtig. Zählen, Vergleichen, Verknüpfen und „steht nicht drin“ klappten. Nichts erfunden.
- **Hauptschwäche:** Eine passende Antwort wird gefunden, die spätere Korrektur oder Ausnahme übersehen.
- **Erste Verbesserungsrunde:** Kurze Chatnachrichten wie „nein, doch erst ab Rev C“ nennen ihr Thema nicht. Sie werden jetzt mit dem Zusammenhang ihres Gesprächs gefunden. Acht vorher schwierige Fragen, je zweimal: vorher 18 von 32 Punkten, danach 24. 16 neue Fragen: vorher und nachher fehlerfrei, also kein Schaden, aber auch kein Beweis für Nutzen.
  Die acht Fragen waren der Anlass der Änderung, der Gewinn ist deshalb eher zu hoch gemessen. Drei der acht blieben unzuverlässig.
- **Schwankung:** Dieselbe Frage kann einmal richtig und einmal falsch beantwortet werden. Unterschiede von ein oder zwei Fragen sind kein Fortschritt.
- **Verbrauch:** rund 40.000 Tokens je Antwort, 200.000 bis 230.000 je Auftrag eines Agenten.
- **Generalprobe:** Ein Helfer nur mit Download und Anleitung kam bis zur Probefrage (die hier an der fehlenden Anmeldung scheitern musste). Neun Stolperstellen gefunden und behoben, darunter: Neue Exporte wurden still übersehen.
- **Sperren:** mit echtem Claude Code unter Linux und Windows gegen einen Ersatz-Server geprüft (`tests/echtes_claude.py`).

## Noch nicht geprüft
- Echte Daten und ihre Formate.
- Das Zusammenspiel der fünf Sessions über Nachrichten.
- Vorgaben deiner Firma für Claude Code.

## Ideen für später
- Befehl, der zeigt, auf welchem Platz ein bestimmter Datensatz bei einer Suche landet.
- Doppelte und fast leere Seiten aus den Trefferlisten halten.
- Zeitzonen vereinheitlichen.
