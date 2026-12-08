# HelixReview — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Writes to the same events.jsonl the Rust side uses, so the UI shows one
# timeline for ingest, agents, workers and web lookups.

import json
import threading
from datetime import datetime, timezone

_lock = threading.Lock()


class EventLog:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, actor, kind, **data):
        ev = {"ts": datetime.now(timezone.utc).isoformat(), "actor": actor, "kind": kind, "data": data}
        with _lock, open(self.path, "a") as f:
            f.write(json.dumps(ev, default=str) + "\n")
        # also echo something short to stdout so the cli isn't silent
        msg = data.get("msg") or data.get("file") or data.get("tool") or ""
        print(f"  [{actor}] {kind} {msg}"[:160], flush=True)
