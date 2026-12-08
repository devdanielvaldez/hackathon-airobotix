#!/usr/bin/env sh
# HelixReview — one command review of a paper folder or collection.
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>
#
#   ./run.sh /path/to/papers [--out ./output]
set -e
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
if [ ! -x core/target/release/helix ]; then
  echo "building rust core (first run only)…"
  cargo build --release --manifest-path core/Cargo.toml -q
fi
PYTHONPATH="$PWD/agents" exec "${HELIX_PYTHON:-python3}" -m helixreview run "$@"
