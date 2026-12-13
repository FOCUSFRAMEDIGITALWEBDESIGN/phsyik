@echo off
rem Startet die bluehende ASCII-Lilie. Beispiel: start.bat --text lilie
cd /d "%~dp0"
where py >nul 2>nul && (py -3 lilie.py --loop %* & goto :ende)
where python >nul 2>nul && (python lilie.py --loop %* & goto :ende)
echo Python 3 wurde nicht gefunden. Bitte von https://www.python.org installieren.
:ende
pause
