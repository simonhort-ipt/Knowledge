# Knowledge

Eine Werkstatt für ein lokales Wissensnetz: Es findet Vorhaben und Themen in Chats, Wiki, Meetings, Notizen, Tickets und Code, verbindet sie und beantwortet Fragen dazu mit geprüften Belegen. Ein Team aus fünf Claude-Code-Sessions misst und verbessert es Runde für Runde.

**Loslegen:** `python start.py` führt dich durch alles. Mehr dazu in [START.md](START.md). Hakt etwas: [HILFE.md](HILFE.md). Warum es so gebaut ist und was gemessen wurde: [ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md).

| Ordner | Inhalt |
|---|---|
| `start.py` | Assistent von den Daten bis zum Start |
| `installieren.py` | Legt das Projekt an, wird vom Assistenten benutzt |
| `diagnose.py` | Zustand als Zahlen, ohne Inhalte, zum Weitergeben |
| `CLAUDE.md` | Damit hilft dir Claude Code in diesem Ordner weiter |
| `vorlage/projekt` | Wissensnetz, Agentenrollen, Wächter |
| `vorlage/pruefstand` | Messskript mit festen Bewertungsregeln |
| `vorlage/demo` | Künstliche Firma mit eingebauten Fallen |
| `tests` | Kompletter Durchlauf ohne echtes Modell |

Dieses Repo enthält nur das Werkzeug. Rohdaten, Testfragen und Antworten gehören nie hierher.
