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
| Ähnlichkeit wird beim Fragen berechnet, nicht beim Bauen | Immer aktuell, keine Bauzeit, und jede Verbindung nennt die Wörter, an denen sie liegt |
| Bestätigte Verbindungen stehen in `netz/gelernt.json`, gelernt wird nur, was beide Male geöffnet wurde, nie aus einer als falsch bewerteten Antwort | Das Netz wird mit jeder Frage dichter, ohne Vermutungen festzuschreiben |
| Berichtigungen des Nutzers liegen beim Prüfstand und gelten nur im Alltag | Sonst stünde die Lösung einer Testfrage im Netz |
| Vermutete Verbindungen helfen beim Suchen, zählen nie als Beleg | Falsche Verbindungen verschlechtern Antworten |
| Erlaubnisliste je Rolle statt Verbotsliste | Die Verbotsliste ließ sich über die Shell umgehen |
| Vor dem Messen wird geprüft, ob der Wächter wirklich lief | Vorgaben einer Firma können Hooks abschalten, ohne dass man es merkt |
| Keine Fehlerhilfe zum Nachlesen, das Werkzeug löst oder erklärt Probleme dort, wo sie auftreten | Was in einer Anleitung stehen muss, fehlt im Werkzeug |
| Projekte liegen direkt im Benutzerordner | Dokumente und Desktop werden in Firmen oft in die Cloud hochgeladen |
| Aktualisieren führt neue Fassung und Änderungen des Bauers zusammen, Regeln und Messung gelten immer neu | Sonst gehen Verbesserungen unbemerkt verloren oder Sperren veralten |
| `wissen/` nicht im Git | Messdateien hätten das Zurücknehmen blockiert |

## Aufbau des Netzes
- Lange Seiten werden an Überschriften geteilt, Tabellenzeilen, Aufgaben und Entscheidungen sind einzeln auffindbar.
- Chatnachrichten werden zu Gesprächen gebündelt und mit ihrem Zusammenhang gefunden.
- Feste Verbindungen kommen nur aus den Rohdaten und tragen ihre Begründung.
- Das Netz wird immer aus allen Rohdaten neu gebaut. Alte Exporte deshalb nie löschen.

## Grenzen
- Wächter und Lesesperre schützen vor Versehen und Abkürzungen, ersetzen aber keine Zugriffsrechte des Betriebssystems.
- Der Code prüft, ob ein Zitat echt ist und gelesen wurde, nicht sicher, ob die Aussage daraus folgt.
- Analyst, Entdecker, Fragensteller und Gegenprüfer lesen freigegebene Rohdaten direkt.
- Bilder und Anhänge werden nicht gelesen.
- Dauerbetrieb (`/loop /runde` beim Architekten) endet nach sieben Tagen. Rechner und Terminals müssen anbleiben.

## Einstellungen in `team.json`
Das Menü stellt Freigaben und Verbrauch ein. Von Hand, für Fortgeschrittene:
- `nicht_sichten`: Quellen, die der Entdecker nicht wie Text liest, etwa Commits.
- `holdout_alle`: alle wie viel Runden die geheimen und alle eigenen Fragen gemessen werden.
- `wiederholungen`, `parallel`, `breite_pro_runde`, `paket_groesse`: Gründlichkeit und Kosten.
- `folgerung_pruefen`: zweiter Aufruf je Antwort, der prüft, ob die Aussage aus dem Zitat folgt.

## Alltag
Fragen aus dem Menü mit „stimmt“ oder „stimmt nicht“ werden Testfragen (Sorte `alltag`), ein Viertel davon geheim. Neue Rohdaten werden vor der ersten Frage von selbst eingelesen. Haben sich die Daten seit der Vergleichsrunde geändert, urteilt der Prüfstand nie automatisch „zurücknehmen“.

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
- **Vergleich ohne Netz:** Claude Code durchsuchte dieselben Rohdaten nur mit normalen Suchbefehlen und eigenen kleinen Skripten. Gleiche 40 Fragen, blind bewertet: 73 von 80 Punkten, das Netz (Stand vor der ersten Verbesserungsrunde) 73 und 74. Verbrauch je Antwort etwa gleich, rund 43.000 zu 40.000 Tokens. **Ein Vorteil des Netzes ist damit nicht belegt.** Vor jedem weiteren Ausbau auf echten Daten vergleichen.
- **Fremde Daten:** [EnterpriseRAG-Bench](https://github.com/onyx-dot-app/EnterpriseRAG-Bench) (MIT-Lizenz, künstliche englische Firma), davon 164.842 Dokumente aus Confluence, Jira, Linear, GitHub, Meetings und Slack.
  - Suche allein, 243 beim Ändern nicht angesehene Fragen: richtiges Dokument unter den ersten 5 Treffern 50 % vorher, 68 % jetzt, unter den ersten 12 59 % und 75 %. Ursache: Zerlegte Wörter zählten so viel wie wörtlich genannte („stack“ fand „haystack“), seltene Wörter so viel wie häufige. Beim Ändern der Suche deshalb immer auch an fremden Daten messen.
  - Ganze Antworten, 16 schwere Fragen, je einmal, blind: mit Netz 93 % der Fakten, Claude direkt auf den Rohdaten 88 %. Der Unterschied hängt an einer einzigen Frage und beweist nichts. Tokens je Antwort rund 35.000 und 38.000.
  - Offen: Die Suche braucht bei ganzen Sätzen auf diesen langen Texten 4 bis 5 Sekunden.
- **Verbinden ohne Nummer:** In 58 fremden Gruppen (Tickets, Chats, PRs, Seiten zum selben Vorhaben) kannte das Netz nur 8 bis 11 % der Verbindungen, fast nur über Ticketnummern. Mit `verwandt` und `vorgang` sind es 72 % (29 Gruppen, die beim Bauen nicht angesehen wurden). Alle früheren Vergleiche „Netz gegen Rohdaten“ liefen also praktisch ohne Verbindungen. Ab Wert 0,6 gilt eine Stelle als stark ähnlich. Alle 16 Treffer dieser Stufe, die nicht in der Musterliste standen, betrafen dem Titel nach dieselbe Sache.
- **Untersuchen, 6 Fragen** (lange Build-Wartezeit, Abweichung vom Arbeitsmodell, Stand der Verifikation; künstliche Firma mit 211.862 Datensätzen, Fragen von einem Helfer ohne Kenntnis des Werkzeugs, je einmal, blind bewertet): Claude direkt auf den Rohdaten 86 bis 88 % der Fakten. Das Netz kam zuerst auf 70 bis 71 %, weil es nur feste Rechenbefehle kannte. Mit freier, nur lesender Auswertung (`sql`) sind es 84 %. Das zweite Ergebnis stammt von denselben Fragen, die Anlass der Änderung waren, ist also eher zu hoch. **Auch hier ist kein Vorteil des Netzes belegt.** Claude direkt durfte dabei eigene Skripte über lokal liegende, vollständige Exporte schreiben. Das ist mehr, als eine Abfrage über Konnektoren kann.
- **Gezielt Fragen gesucht, an denen Claude scheitert** (26.12.2026, künstliche und fremde Firma): Zwei Fragenausdenker kannten nur die Rohdaten, die Antwortenden nur Frage und Daten, die Musterantworten hat ein Dritter geprüft, bewertet wurde blind. In der härteren Runde waren die Lösungen beim Antworten verschlüsselt. Claude direkt auf den lokalen Rohdaten, ohne Zusatzanweisungen: Runde 1 17 von 17 gelöst, Runde 2 (elf härtere) 10 von 11. Das Netz in Runde 2: 9 von 11, je Antwort rund 167.000 Tokens gegen 181.000. An der einen Frage scheiterten beide in je drei Läufen, sie war im Nachhinein nicht eindeutig. **Mit lokalen, vollständigen Daten bringt das Netz auf diesen Daten nichts.** Offen: echte Daten.
- **Knappe Fragen, wie sie der Nutzer wirklich stellt** (3 Fragen, je zweimal, blind, gleicher Maßstab wie bei der ausführlichen Fassung): Claude direkt im Schnitt 89 % der Kernpunkte, das Netz 62 %. Ausführlich gestellt lagen beide bei fast 100 %. Beide schwanken stark, das Netz bei „alle Hauptverantwortlichen auflisten“ zwischen 1 und 9 von 13. Typischer Fehler: veraltete Wiki-Liste abgeschrieben, spätere Übergaben im Chat nicht gesucht. **Ziel ist deshalb: kurze Frage, volle Sorgfalt.** Achtung: In allen Vergleichen mit der künstlichen Firma waren im Netz keine Themen erfasst (`themen` leer), der Entdecker lief nie. Dieser Teil ist ungetestet.
- **Prüfplan und Register** (26.12.2026, 6 neue knappe Fragen von zwei Helfern, die beides nicht kannten; je einmal, blind bewertet, Lösungen beim Antworten verschlüsselt): Claude direkt 17 von 20 Kernfakten, 5 von 6 gelöst. Claude direkt mit Prüfplan 20 von 20, 6 von 6. Das Netz mit Prüfplan und Register 20 von 20, 6 von 6. Der ganze Unterschied hängt an **einer** Frage, das ist kein Beweis. **Ein Nutzen des Registers ist nicht belegt**, und es führte eine überholte Zuständigkeit als gültig.
  Der Prüfplan steht in `antworter.md`. `netz/register.py` bleibt ungenutzt liegen: Es wird nie von selbst gefüllt. Kosten beim Füllen: künstliche Firma 0,7 Millionen Zeichen (31 Aufrufe), fremde Daten 97 Millionen Zeichen (rund 4.000 Aufrufe).
- **Lernen:** Aus 6 Antworten kamen nur 10 Verbindungen. Deshalb gehen jetzt auch vom Nutzer bestätigte Untersuchungen als Ausgangspunkt in ähnliche Fragen ein, nie beim Messen. Ob Antworten dadurch besser werden, ist nicht gemessen.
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
