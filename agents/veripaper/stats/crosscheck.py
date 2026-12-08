# VeriPaper — supplied data vs paper text
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# For every supplied table, look for its distinctive numbers in the paper
# (values with decimals like 0.581 — integers like "3" match everything).
# Tells us which rows of the data are actually backed by a page of the paper
# and which values never appear there (typos, different versions, or numbers
# only in figures).

import csv
import re
from pathlib import Path

MAX_CELLS = 3000  # huge supplementary sheets aren't transcriptions of the paper


def _distinctive(cell):
    c = cell.strip().replace(",", "")
    if re.fullmatch(r"-?\d+\.\d{2,}", c):
        return c
    if re.fullmatch(r"\d{3,}", c) and not re.fullmatch(r"(19|20)\d\d", c):
        return c  # counts like 605, 2434
    return None


def _forms(v):
    # 0.581 is often printed as .581 in older journals; 2434 as 2,434
    out = {v}
    if v.startswith("0."):
        out.add(v[1:])
    if re.fullmatch(r"\d{4,}", v):
        out.add(f"{int(v):,}")
    return out


def run(ctx):
    pages = []
    for f in ctx.inventory["files"]:
        if f["kind"] in ("paper", "supplement"):
            for p in range(1, (f.get("pages") or 0) + 1):
                t = re.sub(r"\s+", " ", ctx.page_text(f["path"], p) or "")
                pages.append((f["path"], p, t))
    items = []
    for f in ctx.inventory["files"]:
        if f["kind"] != "table":
            continue
        for sh in f.get("sheets", []):
            if sh["rows"] * sh["cols"] > MAX_CELLS:
                continue
            path = Path(ctx.derived) / "tables" / sh["csv"]
            rows = list(csv.reader(open(path, newline="", encoding="utf-8", errors="replace")))
            cells = [(ri, v) for ri, row in enumerate(rows, 1) for v in map(_distinctive, row) if v]
            total = len(cells)
            if total == 0:
                continue
            # full-precision values (0.390445567294442) mean raw/derived data, not a
            # transcription of a printed table: text matching is meaningless there
            # and it needs a real re-analysis (that's the agents' job). Decide this
            # before searching — those sheets are the big ones.
            decs = sorted(len(v.split(".")[1]) for _, v in cells if "." in v)
            if decs and decs[len(decs) // 2] > 4:
                items.append({"item": f"Data ↔ paper cross-check: {f['path']}" + (f" [{sh['name']}]" if sh["name"] else ""),
                              "status": "not_run", "evidence": [], "agent": "crosscheck",
                              "detail": f"Raw-precision data ({total} values, median {decs[len(decs) // 2]} decimals): not a transcription of a "
                                        f"paper table, so text matching does not apply; needs re-analysis."})
                continue
            found, missing, page_hits = [], [], {}
            for ri, v in cells:
                rx = re.compile("|".join(rf"(?<![\d.]){re.escape(x)}(?![\d])" for x in _forms(v)))
                hit = next(((file, p, t) for file, p, t in pages if rx.search(t)), None)
                if hit:
                    found.append((ri, v, hit))
                    page_hits.setdefault((hit[0], hit[1]), []).append(v)
                else:
                    missing.append((ri, v))
            ev = []
            # cite the data rows and the paper pages that back them (up to 3 each)
            for ri, v, (file, p, t) in found[:3]:
                i = next(t.find(x) for x in _forms(v) if t.find(x) >= 0)
                ev.append({"file": file, "page": p, "quote": t[max(0, i - 40): i + len(v) + 40].strip()})
            for ri in sorted({r for r, _ in missing})[:3]:
                ev.append({"file": f["path"], "row_start": ri, "row_end": ri, "quote": " | ".join(rows[ri - 1])})
            share = len(found) / total
            status = "verified" if not missing else ("failed" if share < 0.5 else "verified")
            detail = (f"{len(found)}/{total} distinctive values of {f['path']}"
                      f"{' sheet ' + sh['name'] if len(f.get('sheets', [])) > 1 else ''} appear in the paper text"
                      f" (pages: {', '.join(sorted({f'{a} p.{b}' for a, b in page_hits}))})." if found else
                      f"None of the {total} distinctive values of {f['path']} appear in the paper text.")
            if missing:
                detail += f" Not found in text: {', '.join(f'row {r}: {v}' for r, v in missing[:8])}" + (" …" if len(missing) > 8 else "") + \
                          " (may come from figures, or differ from the published numbers)."
            items.append({"item": f"Data ↔ paper cross-check: {f['path']}", "status": status, "detail": detail,
                          "evidence": ev, "agent": "crosscheck", "found": len(found), "missing": len(missing)})
    return items
