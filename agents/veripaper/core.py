# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Thin bridge to the Rust `veripaper` binary. Anything heavy (pdf parsing, search,
# running code, fetching pages) goes through here.

import json
import subprocess

from .config import core_bin


class CoreError(RuntimeError):
    pass


def _run(args, stdin=None, timeout=600):
    p = subprocess.run([str(core_bin()), *args], input=stdin, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise CoreError(p.stderr.strip()[-800:] or f"veripaper {args[0]} failed")
    return json.loads(p.stdout) if p.stdout.strip() else None


def ingest(paper_dir, out_root):
    return _run(["ingest", str(paper_dir), "--out", str(out_root)])


def search(derived, query, k=8, file=None, vec=None):
    args = ["search", str(derived), query, "-k", str(k)]
    if file:
        args += ["--file", file]
    if vec:
        args += ["--vec", json.dumps(vec)]
    return _run(args)


def index_set(derived, embedder, rows):
    payload = "\n".join(json.dumps({"id": i, "vector": v}) for i, v in rows)
    return _run(["index-set", str(derived), "--embedder", embedder], stdin=payload)


def verify(derived, reqs):
    return _run(["verify", str(derived)], stdin=json.dumps(reqs))


def worker(root, lang, code, inputs=(), purpose=None, timeout_secs=None, wid=None):
    req = {"lang": lang, "code": code, "inputs": list(inputs), "purpose": purpose, "timeout_secs": timeout_secs, "id": wid}
    return _run(["worker", "--root", str(root)], stdin=json.dumps(req), timeout=(timeout_secs or 120) + 30)


def fetch(url, cache):
    return _run(["fetch", url, "--cache", str(cache)], timeout=60)


def websearch(query, n=8):
    return _run(["websearch", query, "-n", str(n)], timeout=60)
