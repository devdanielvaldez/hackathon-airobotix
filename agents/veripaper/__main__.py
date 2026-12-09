# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
#   python -m veripaper run <papers_folder> [--out ./output]
#   python -m veripaper project <workspace/projects/<id>>   (used by the API)

import argparse
import time

from .config import env
from .pipeline import review_collection, review_project


def main():
    ap = argparse.ArgumentParser(prog="veripaper", description="VeriPaper — AI review of scientific papers (Daniel Valdez)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="review a paper folder or a collection of paper folders")
    r.add_argument("input")
    r.add_argument("--out", default=env("VERIPAPER_OUTPUT", "./output"))
    r.add_argument("--workspace", default=env("VERIPAPER_WORKSPACE", "./workspace"))
    p = sub.add_parser("project", help="review a project created in the web UI")
    p.add_argument("dir")
    sub.add_parser("llm-status", help="print which LLM provider a run would use (json)")
    a = ap.parse_args()
    if a.cmd == "llm-status":
        import json

        from .llm import status
        print(json.dumps(status()))
        return

    t0 = time.time()
    if a.cmd == "run":
        ds = review_collection(a.input, a.out, a.workspace)
        print(f"\ndone: {len(ds)} dossiers in {time.time() - t0:.1f}s → {a.out}")
    else:
        review_project(a.dir)


if __name__ == "__main__":
    main()
