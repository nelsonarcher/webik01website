#!/usr/bin/env bash
# One-command start: ./run.sh   (then open http://localhost:5000)
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
exec .venv/bin/python run.py
