@echo off
rem Startet den Assistenten. Doppelklick genuegt.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist start.py (
  echo Bitte zuerst die ZIP-Datei entpacken: Rechtsklick, "Alle extrahieren". Dann start im entpackten Ordner oeffnen.
  goto ende
)
call :suche
if not defined PY (
  echo Python fehlt. Ich versuche es zu installieren. Abbrechen mit Strg+C.
  pause
  winget install -e --id Python.Python.3.13
  call :suche
)
if not defined PY (
  echo Python bitte installieren oder bei der IT anfragen: https://www.python.org/downloads
  goto ende
)
%PY% start.py %*
:ende
if not defined WERKSTATT_CLAUDE pause
exit /b

:suche
for %%P in ("py -3" "python" "%LocalAppData%\Programs\Python\Python313\python.exe") do (
  if not defined PY call :probe %%P
)
exit /b

:probe
%~1 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=%~1"
exit /b
