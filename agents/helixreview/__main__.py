# HelixReview — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
#   python -m helixreview run <papers_folder> [--out ./output]
#   python -m helixreview project <workspace/projects/<id>>   (used by the API)

import argparse
import time

from .config import env
from .pipeline import review_collection, review_project


def main():
    ap = argparse.ArgumentParser(prog="helixreview", description="HelixReview — AI review of scientific papers (Daniel Valdez)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="review a paper folder or a collection of paper folders")
    r.add_argument("input")
    r.add_argument("--out", default=env("HELIX_OUTPUT", "./output"))
    r.add_argument("--workspace", default=env("HELIX_WORKSPACE", "./workspace"))
    p = sub.add_parser("project", help="review a project created in the web UI")
    p.add_argument("dir")
    a = ap.parse_args()

    t0 = time.time()
    if a.cmd == "run":
        ds = review_collection(a.input, a.out, a.workspace)
        print(f"\ndone: {len(ds)} dossiers in {time.time() - t0:.1f}s → {a.out}")
    else:
        review_project(a.dir)


if __name__ == "__main__":
    main()
