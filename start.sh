#!/usr/bin/env bash
# Startet die bluehende ASCII-Lilie.  Beispiel: ./start.sh --text lilie
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1; then PY=python
else echo "Python 3 wurde nicht gefunden. Bitte von https://www.python.org installieren."; exit 1
fi
exec "$PY" lilie.py --loop "$@"
