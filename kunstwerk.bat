@echo off
rem Startet die endlose Lilien-Ausstellung (Kunstwerk-Modus).
cd /d "%~dp0"
where py >nul 2>nul && (py -3 kunstwerk.py %* & goto :ende)
where python >nul 2>nul && (python kunstwerk.py %* & goto :ende)
echo Python 3 wurde nicht gefunden. Bitte von https://www.python.org installieren.
:ende
pause
