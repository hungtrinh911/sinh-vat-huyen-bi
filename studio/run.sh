#!/bin/bash
# Mở web app ở http://127.0.0.1:7860
cd "$(dirname "$0")"
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
( sleep 2; open "http://127.0.0.1:${PORT:-7860}" 2>/dev/null ) &
exec "$PY" app.py
