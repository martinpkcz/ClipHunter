#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -z "${PYTHON:-}" ]; then
    PYTHON=python3
    for v in python3.12 python3.11 python3.10; do
        if command -v "$v" >/dev/null; then PYTHON=$v; break; fi
    done
fi
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install -r requirements-ai.txt
echo 'Done. Restart with bash start.sh'
