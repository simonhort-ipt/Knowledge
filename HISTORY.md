# Verlauf und Learnings

Was wir probiert haben, was dabei herauskam, und was wir nicht noch einmal tun. Stand: 26.12.2026.
**Vor jedem neuen Ansatz lesen.** Einzelheiten zum Werkzeug stehen in `ENTSCHEIDUNGEN.md`.

Alle Messwerte stammen aus **künstlichen Daten**. Auf echten Daten wurde hier nie gemessen.

## Kurz

- **Ziel:** Kurze Fragen zu Arbeitsdaten (Jira, Confluence, Bitbucket, Jenkins, Chats, Meetings, Notizen) verlässlich und belegt beantworten, auch Untersuchungen ("Warum dauert der Build so lange?").
- **Gebaut:** Die "Wissensnetz-Werkstatt": lokales Netz (SQLite), Suche, Verbindungen, Prüfstand, Agentenrollen, geführte Einrichtung.
- **Ergebnis:** Das Netz hat in keinem Vergleich nachweisbar besser geantwortet als Claude direkt auf den lokalen Rohdaten.
- **Was geholfen hat:** ein kurzer Prüfplan in der Anweisung.
- **Offen:** Auf der Arbeit, mit echten Daten, werden Fragen laut Nutzer nicht gut beantwortet. Warum, wissen wir nicht. Kein Test hier hat das nachgestellt.

## Braucht es eine Wissensbasis?

Nach diesen Tests: **zum Beantworten nein**, solange Claude die Rohdaten vollständig als lokale Dateien hat und darüber suchen und rechnen darf.

Einschränkungen:
- Künstliche Daten sind sauberer und einfacher als echte (andere Namen für dieselbe Sache, Lücken, Widersprüche).
- Über Konnektoren statt lokaler Dateien wurde nicht gemessen. Dort kann Claude nicht frei rechnen und sieht nicht alles.
- Nützlich sein könnten kleine, gepflegte Hilfen (wie heißt was, wo steht was, was wurde berichtigt). Das ist noch nicht gemessen.

## Verlauf

| Wann | Was | Ergebnis |
|---|---|---|
| vorher | Nutzer hatte einen eigenen Agenten-Versuch mit rund 40 Testfragen | nur "halb gut" |
| 22.12. | Entwürfe: reine Anweisungsdatei, Agenten-Paket, Antwort-Team-Prototyp | alle verworfen |
| 22.12. | Werkstatt gebaut: Netz, fünf dauerhafte Sessions, festes Messskript, Themen | Tests grün, Antwortqualität noch ungemessen |
| 25.12. | Abgesichert: Erlaubnisliste je Rolle, Lesesperre, geheime Fragen | Sperren mit echtem Claude Code geprüft |
| 25.12. | Probelauf, 5.287 Datensätze, 21 Fragen | 15 von 16, nach Korrekturen alle |
| 25.12. | Harter Test, 172.769 Datensätze, 40 Fragen, je zweimal | 87,5 % (schlechterer Lauf zählt) |
| 25.12. | Erste Verbesserung: Chatnachrichten mit Gesprächszusammenhang | 18 auf 24 von 32 Punkten, eher zu hoch |
| 25.12. | Vergleich ohne Netz, gleiche 40 Fragen | 73 (ohne) gegen 73 und 74 (mit): kein Vorteil |
| 25.12. | Bedienung: Doppelklick, Menü, keine Hilfedatei | Installation auf echtem Firmenrechner ungeprüft |
| 26.12. | Fremde Daten (EnterpriseRAG-Bench, 164.842 Dokumente) | Suche verbessert (59 auf 75 % unter 12 Treffern), Antworten 93 gegen 88 %: eine Frage Unterschied |
| 26.12. | Verknüpfen ohne gemeinsame Nummer | 8 bis 11 % auf 72 % der bekannten Verbindungen, ohne messbaren Gewinn bei Antworten |
| 26.12. | 6 Untersuchungsfragen | Netz erst 70 %, mit freiem Rechnen 84 %, Claude direkt 86 bis 88 % |
| 26.12. | Gezielt gesuchte schwere Fragen | Claude direkt 17/17 und 10/11, Netz 9/11 |
| 26.12. | 3 knappe Fragen des Nutzers | Claude direkt 89 %, Netz 62 %; ausführlich gestellt beide fast 100 % |
| 26.12. | 6 neue knappe Fragen, je einmal | Claude 85 %, Claude mit Prüfplan 100 %, Netz mit Prüfplan und Register 100 % |

## Was geklappt hat

- **Prüfplan** gegen knappe Fragen (Stand heute? vollständig? später geändert? wen trifft es?). Kostet nichts. Beleg bisher: eine Frage Unterschied bei sechs.
- **Freies Rechnen** über die Daten statt fester Befehle.
- **Belegpflicht** mit wörtlichem Zitat, per Code geprüft. In den Tests wurde nichts erfunden.
- **"Steht nicht drin"** wurde richtig erkannt.
- **Saubere Messung:** Fragenausdenker, Antwortende und Richter getrennt, blind bewertet, Lösungen verschlüsselt.

## Was nicht geklappt hat

| Ansatz | Warum nicht |
|---|---|
| Wissensnetz als Ersatz fürs direkte Lesen | kein belegter Vorteil, viel Aufwand |
| Vorab gefülltes Register (wer ist zuständig, was gilt) | kein Vorteil, führte Veraltetes als gültig, Füllen bei großen Daten zu teuer (97 Mio. Zeichen) |
| Mehr Verbindungen im Netz | mehr Verbindungen, aber nicht messbar bessere Antworten |
| Fünf Sessions mit Verbesserungsrunden | nie vollständig mit echten Modellen gelaufen |
| Lernen aus Antworten | nur 10 Verbindungen aus 6 Antworten, Nutzen ungemessen |
| Themen-Entdecker | ein Auftrag kostete rund 230.000 Tokens, in keinem Vergleich eingesetzt |
| Netz rund um Ticketnummern | Vorhaben stehen oft nur in Chats, Wiki, Meetings |
| Graphdatenbank, Vektorsuche | verworfen, bevor ein Bedarf belegt war |

## Typische Fehler beim Antworten

1. Eine passende Stelle wird gefunden, die **spätere Korrektur** übersehen.
2. **Veraltete Übersichtsseiten** werden abgeschrieben.
3. Listen sind **unvollständig**.
4. Dieselbe Frage ist mal richtig, mal falsch (**Schwankung**).

## Fehler in unserem eigenen Vorgehen

- **Zu viel gebaut, bevor gemessen wurde.** Der Vergleich ohne Netz hätte am Anfang stehen müssen.
- **Zu leichte Fragen und Daten** ließen die Quote gut aussehen. Erst der Nutzer hat nachgefragt.
- **Fragen mit viel Kontext** gestellt. So fragt niemand im Alltag.
- **An denselben Fragen verbessert und gemessen** (mehrfach, jeweils vermerkt).
- **Kleine Stichproben:** oft ein oder zwei Fragen Unterschied. Das ist kein Fortschritt.
- **Kontingent:** Große Vergleiche liefen ins 5-Stunden-Limit.

## Regeln für jeden neuen Versuch

1. Zuerst der einfachste Weg (Claude direkt, mit guter Anweisung). Alles Weitere muss ihn schlagen.
2. So fragen wie der Nutzer: ein Satz, ohne Kontext.
3. Neue Fragen für die Messung, nie die, an denen verbessert wurde.
4. Blind bewerten, mindestens zweimal je Frage.
5. Echte Fehlfälle aus dem Alltag zählen mehr als jeder künstliche Test.

## Arbeitsweise und Aufwand

- Gebaut und gemessen in einer Cloud-Umgebung, gesteuert vom Handy. Stand: Python-Standardbibliothek, automatische Tests unter Windows und Linux.
- Messungen mit Helfern (Unteragenten): je eigene Rolle, ohne Wissen voneinander. Die letzte Messung brauchte 26 Helfer (4 Register, 1 Ordnen, 2 Fragen, 18 Antworten, 1 Richter). Die Gesamtzahl über alle Messungen wurde nicht mitgezählt.
- Verbrauch je Antwort: etwa 40.000 Tokens im ersten Vergleich, 170.000 bis 180.000 bei schweren Untersuchungen.

## Nie ausprobiert

- Echte Daten und echte Fragen des Nutzers.
- Abfrage über Konnektoren statt lokaler Dateien.
- Selbstständiges Lernen aus Rückfragen im Alltag (nächster Ansatz, siehe `ENTWURF.md`).
