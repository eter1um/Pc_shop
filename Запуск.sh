#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    python3.13 -m venv .venv
fi
if ! .venv/bin/python -c "from PyQt6 import QtCharts; import psycopg2, openpyxl" 2>/dev/null; then
    .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python demo.py "$@"
