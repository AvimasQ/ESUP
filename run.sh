#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r server/requirements.txt
fi

PORT="${PORT:-42420}"
exec .venv/bin/uvicorn server.app.main:app --host 0.0.0.0 --port "$PORT" --reload
