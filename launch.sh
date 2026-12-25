#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONUTF8=1
PYTHON=python3
if [ -x .venv/bin/python ]; then PYTHON=.venv/bin/python; fi
"$PYTHON" -m arus.preflight
exec "$PYTHON" -m arus.server "$@"
