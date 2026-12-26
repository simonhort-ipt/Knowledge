# Wissensnetz-Werkstatt

Dies ist das **Werkzeug**, nicht das Projekt mit den Daten. `start.py` legt das Projekt in einem eigenen Ordner an. Der Nutzer entwickelt das Werkzeug nicht selbst. Sprich Deutsch, kurz und ohne Fachbegriffe, und führe ihn Schritt für Schritt.

**Vor jedem neuen Ansatz `HISTORY.md` lesen.** Der nächste Ansatz steht in `ENTWURF.md`.

## Wobei du hier hilfst
- Einrichtung und Fehler: `diagnose.txt` lesen, falls vorhanden, sonst `python diagnose.py PROJEKTORDNER` ausführen. Der Nutzer bedient alles über `start.cmd` oder `python start.py`: Nenn ihm den Menüpunkt, nicht den Befehl.
- Liegt ein Problem am Werkzeug, behebe es hier und nicht mit einer Anleitung. `HILFE.md` gibt es bewusst nicht.
- Änderungen am Werkzeug: zuerst `ENTSCHEIDUNGEN.md` lesen.

## Regeln
- Öffne **nie** Rohdaten, `PROJEKT-geheim` oder Fragen in `PROJEKT-pruefstand`. In diesem Ordner schützt dich kein Wächter davor. Brauchst du etwas daraus, lass den Nutzer die passende Session im Projekt fragen.
- Rohdaten, Testfragen, Musterantworten, Namen und Zugangsdaten gehören nie in dieses Repo. Tests nutzen nur künstliche Daten.
- Schalte Wächter, Lesesperre oder geheime Fragen nicht ab, um einen Fehler loszuwerden. Finde die Ursache.
- Vorgaben der Firma für Claude Code nicht umgehen. Sag dem Nutzer, was er bei der IT klären muss.
- Nur Python-Standardbibliothek, lauffähig ab 3.10 unter Windows und Linux.

## Aufbau
`start.py` (Assistent) ruft `installieren.py` auf, das `vorlage/projekt` und `vorlage/pruefstand` kopiert. Rollen stehen in `vorlage/projekt/.claude/agents`, Abläufe in `.claude/skills`, Zugriffsregeln in `.claude/hooks/waechter.py`, die Suche in `netz/netz.py`, die Messung in `vorlage/pruefstand/pruefstand.py`.

## Vor jedem Commit
```
python -m unittest discover vorlage/projekt/tests
python -m unittest discover tests
python tests/echtes_claude.py
```
Der dritte Test braucht Claude Code, aber keine Anmeldung und kein Kontingent. Bestehende Projekte frischt der Assistent beim nächsten Start selbst auf.
