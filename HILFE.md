# Wenn etwas hakt

Erste Hilfe in dieser Reihenfolge:

1. **Denselben Befehl noch einmal:** `python start.py PROJEKTORDNER` macht an der offenen Stelle weiter.
2. **Zustand ansehen:** `python diagnose.py PROJEKTORDNER` nennt nur Zahlen, Versionen und Fehlertypen, keine Inhalte.
3. **Claude Code in diesem Ordner öffnen** (`claude`), die Ausgabe der Diagnose einfügen und das Problem schildern. `CLAUDE.md` erklärt ihm das Werkzeug.

## Einrichtung

| Was du siehst | Was hilft |
|---|---|
| `python` wird nicht gefunden | `py start.py` versuchen. Dann muss `python` in den PATH, weil die Agenten diesen Befehl benutzen. Öffnet sich der Microsoft Store: Einstellungen, „Aliase für die App-Ausführung“, `python.exe` ausschalten |
| `claude` wird nicht gefunden | Das VS-Code-Plugin allein reicht nicht. Claude Code als Kommandozeile installieren, danach Terminal **und** VS Code neu öffnen |
| „Ausführung von Skripts ist deaktiviert“ | Entweder `claude.cmd` statt `claude` tippen oder die IT nach der freigegebenen Installation fragen |
| Anmeldung klappt nicht | `claude` einmal von Hand starten und mit dem Konto des Arbeitgebers anmelden. Hinter einem Firmen-Proxy brauchst du meist `HTTPS_PROXY` und für eigene Zertifikate `NODE_EXTRA_CA_CERTS`, die Werte kennt die IT |
| Git kann nicht speichern | `git config --global user.name "Dein Name"` und `git config --global user.email "du@firma"` |
| Quelle fehlt bei „Erkannte Quellen“ | Jede Quelle braucht einen eigenen Unterordner. Lose Dateien im Sammelordner werden nicht aufgenommen |
| „Nicht alle Rohdaten sind im Netz“ | `wissen/BESTAND.md` nennt, was fehlt. Der Assistent öffnet Claude dafür noch einmal |
| Sehr lange Pfade scheitern | Projekt kurz ablegen, etwa `C:\netz`. Nicht in OneDrive: Das sperrt Dateien und lädt sie hoch |

## Sperren

| Was du siehst | Was hilft |
|---|---|
| „Claude Code hat den Wächter nicht geladen“ | `claude` im Projektordner starten und dem Ordner vertrauen. Bleibt es dabei, lässt die IT wohl nur eigene Hooks zu (`allowManagedHooksOnly`). `/status` zeigt, ob Vorgaben der Firma gelten. **Ohne Wächter nicht starten**, die Sperren wirken dann nicht |
| Ein Agent meldet „gesperrt“ | Meist richtig so. Braucht er den Zugriff wirklich, zuerst mit Claude in diesem Ordner klären, welche Rolle was darf |
| Eine Quelle nachträglich freigeben | In `team.json` unter `freigabe` ergänzen, dann `python start.py PROJEKTORDNER`. Vorher Freigabe klären |

## Betrieb

| Was du siehst | Was hilft |
|---|---|
| Kein Agent reagiert auf den anderen | Im wartenden Terminal „weiter“ tippen. Alle Aufträge stehen auch als Datei in `wissen/auftraege`. Kommt nie etwas an, hat die Firma Nachrichten zwischen Sessions vielleicht abgeschaltet (`crossSessionInbound`). Dann jede Rolle so anstoßen |
| Terminal geschlossen | Strg+Umschalt+B startet alle neu. Der Stand liegt in Dateien, nichts geht verloren |
| Kontingent aufgebraucht | Warten, dann „weiter“. Dauerhaft: `hoechstens_fragen_pro_runde` auf 10 bis 15 setzen, `sichten_pro_auftrag` senken. Vorher schätzen: `python ../PROJEKT-pruefstand/pruefstand.py runde --nur-schaetzen` |
| Viele technische Fehler in einer Runde | Meist Zeitüberschreitung oder Limit. `parallel` auf 1 setzen |
| Quote fällt plötzlich | Der Prüfer schlägt vor, die Änderung zurückzunehmen. Gibt es keine Änderung, ist es Zufall: Einzelne Fragen schwanken zwischen zwei Läufen |
| Quote ist sofort sehr hoch | Fragen sind vielleicht zu leicht. Neue schwere ergänzen: spätere Korrekturen, Vergleiche, Zählungen, Dinge, die nicht in den Daten stehen |
| „Die Plattform speichert Fragetexte“ | Ein Protokoll schreibt Fragen mit. Fundort steht in der Meldung. Geheime Fragen werden bis dahin nicht gestellt |

## Daten aktualisieren

Neue Exporte in **neue** Ordner neben die alten legen, alte nie löschen. Danach dem Architekten sagen: „Neue Daten, bitte neu bauen, messen und ohne Codeänderung annehmen.“

## Neue Version einspielen

Alle Agenten beenden, dann `python installieren.py PROJEKTORDNER --aktualisieren`. Geänderte Dateien bleiben als `.alt` daneben, auch Verbesserungen des Bauers an `netz/`. Die müssen danach wieder zusammengeführt werden, am besten mit Claude. Adapter, Themen und `team.json` bleiben, wie sie sind.

## Alles entfernen

Vier Ordner löschen: `PROJEKT`, `PROJEKT-pruefstand`, `PROJEKT-geheim` und bei der Demo `PROJEKT-rohdaten`. Deine Originaldaten liegen woanders und bleiben unberührt.
