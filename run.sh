#!/usr/bin/env sh
# VeriPaper — one command review of a paper folder or collection.
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>
#
#   ./run.sh /path/to/papers [--out ./output]
#   ./run.sh ui                               web UI on http://127.0.0.1:8787
set -e
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
if [ ! -x core/target/release/veripaper ]; then
  echo "building rust core (first run only)…"
  cargo build --release --manifest-path core/Cargo.toml -q
fi
# ./run.sh ui  → build the web UI (first run) and serve api + UI on :8787
if [ "$1" = "ui" ]; then
  if [ ! -f web/dist/index.html ]; then
    echo "building web ui (first run only)…"
    (cd web && npm install --silent && npm run build --silent)
  fi
  echo "VeriPaper UI → http://${VERIPAPER_HOST:-127.0.0.1}:${VERIPAPER_PORT:-8787}"
  exec ./core/target/release/veripaper serve
fi
PYTHONPATH="$PWD/agents" exec "${VERIPAPER_PYTHON:-python3}" -m veripaper run "$@"
