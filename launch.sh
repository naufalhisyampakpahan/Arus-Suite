#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1
python3 -m arus.preflight || exit 1
exec python3 -m arus.server "$@"
