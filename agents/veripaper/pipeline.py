# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# End to end: ingest → claims → plan → agents (parallel) → verify citations →
# dossier. Then the collection summary across all papers.

import json
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import appraisal, core, dossier
from .agents.base import Agent
from .agents import research
from .agents.orchestrator import extract_claims, plan_agents
from .config import env, env_num
from .context import PaperContext
from .events import EventLog
from .stats import crosscheck, statcheck

LOADER = r'''
# auto data check: can every supplied table be read, and what's in it
import csv, glob, json, os
out = []
for p in sorted(glob.glob("inputs/*")):
    if not p.lower().endswith((".csv", ".tsv")):
        continue
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        rows = list(csv.reader(f, delimiter="\t" if p.endswith(".tsv") else ","))
    width = max((len(r) for r in rows), default=0)
    numeric = sum(1 for r in rows for c in r if c.replace(".", "", 1).replace("-", "", 1).strip().isdigit())
    out.append({"file": os.path.basename(p), "rows": len(rows), "cols": width, "numeric_cells": numeric})
print(json.dumps(out))
'''


def collection_papers(root):
    root = Path(root)
    if any(root.glob("*.pdf")):
        return [root]
    return sorted(p for p in root.iterdir() if p.is_dir() and any(p.glob("*.pdf")))


def review_paper(paper_dir, derived_root, run_root, log_path, workspace):
    paper_dir = Path(paper_dir)
    pid = paper_dir.name
    t0 = time.time()
    log = EventLog(Path(log_path))
    derived = Path(derived_root) / pid
    if not (derived / "inventory.json").exists():
        log.emit("pipeline", "ingest", msg=pid)
        core.ingest(paper_dir, derived_root)

    ctx = PaperContext(pid, paper_dir, derived, Path(run_root) / pid, log_path, workspace)
    log.emit("orchestrator", "start", msg=pid, model=ctx.llm.name)

    maybe_embed(ctx)
    # deterministic checks first: free, instant, and the agents get them as hints
    auto = statcheck.run(ctx) + crosscheck.run(ctx)
    ctx.auto_checks = auto
    log.emit("statcheck", "done", msg=f"{len(auto)} checks, {sum(a['status'] == 'failed' for a in auto)} failed")
    meta = extract_claims(ctx)
    claims = meta.get("claims", [])
    log.emit("orchestrator", "claims", msg=f"{len(claims)} claims", claims=[c["text"][:120] for c in claims])
    (ctx.run_dir / "claims.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))

    reports = []
    if ctx.llm.enabled and claims:
        plan = plan_agents(ctx, meta)
        (ctx.run_dir / "plan.json").write_text(json.dumps(plan, indent=2))
        by_id = {c["id"]: c for c in claims}
        agents = [Agent(ctx, a["name"], a["role"], [by_id[i] for i in a.get("claims", []) if i in by_id] or claims, a.get("focus", ""),
                        max_steps=env_num("VERIPAPER_AGENT_MAX_STEPS", 10)) for a in plan]
        with ThreadPoolExecutor(max_workers=len(agents)) as pool:
            for fut in [pool.submit(a.run) for a in agents]:
                try:
                    reports.append(fut.result())
                except Exception as e:
                    log.emit("orchestrator", "agent.error", msg=str(e)[:300])
        # second pass: one targeted agent for claims the specialists couldn't assess
        reports += research.gap_round(ctx, claims, dossier.merge_claims([dict(c) for c in claims], reports))
    else:
        log.emit("orchestrator", "offline", msg="no LLM key: claims located, not judged")

    # deterministic checks that run regardless of the LLM
    checks = [x for r in reports for x in (r.get("data_code_checks") or [])]
    checks += auto + auto_data_checks(ctx)
    problems = [x for r in reports for x in (r.get("problems") or [])] + dossier.readme_gaps(ctx)
    for a in auto:
        if a["status"] == "failed" and a["agent"] == "statcheck":
            problems.append({"type": "documented_problem", "agent": "statcheck", "description": a["detail"],
                             "evidence": [dict(e) for e in a["evidence"]]})
    # models sometimes return {"question": ...} objects instead of strings
    questions = list(dict.fromkeys(
        (q if isinstance(q, str) else str(q.get("question") or q.get("text") or next(iter(q.values()), "")) if isinstance(q, dict) else str(q)).strip()
        for r in reports for q in (r.get("questions") or [])))
    questions = [q for q in questions if q]

    # methods appraisal against the matching reporting guideline
    appr = appraisal.appraise(ctx, meta)

    # citation verification over everything that carries evidence
    claim_items = [{"evidence": [{k: c.get(k) for k in ("file", "page", "section", "quote")}]} for c in claims]
    assessments = [a for r in reports for a in (r.get("assessments") or [])]
    appr_items = (appr.get("items") or []) + (appr.get("risk_of_bias") or [])
    stats, rejected = dossier.verify_evidence(ctx, claim_items + assessments + checks + problems + appr_items)
    for c, ci in zip(claims, claim_items):
        if ci["evidence"]:
            c.update({k: ci["evidence"][0].get(k) for k in ("file", "page", "section")})
            c["location_verified"] = True
        else:
            c["location_verified"] = False
    if rejected:
        (ctx.run_dir / "rejected_citations.json").write_text(json.dumps(rejected, indent=2, ensure_ascii=False))
    log.emit("verifier", "citations", **stats)

    merged = dossier.merge_claims(claims, reports)
    challenges = research.skeptic(ctx, merged)
    for c in merged:
        c["certainty"] = appraisal.certainty(c)
    dossier.attach_related_checks(merged, auto)
    repro = appraisal.reproducibility(checks, reports)
    syn = dossier.synthesize(ctx, meta, merged, checks, problems, questions, appr, repro)
    if ctx.llm.enabled:
        rec, conf, why = appraisal.calibrate(syn["recommendation"], syn["confidence"], merged, appr, repro)
        if (rec, conf) != (syn["recommendation"], syn["confidence"]):
            syn["recommendation_rationale"] = (syn.get("recommendation_rationale", "") + f" [Calibrated from {syn['recommendation']} "
                                               f"({syn['confidence']}) to {rec} ({conf}) by rule: " + "; ".join(why) + ".]").strip()
            syn["recommendation"], syn["confidence"] = rec, conf
    d = {
        "paper_id": pid, "title": meta.get("title") or pid, "doi": meta.get("doi"), "field": meta.get("field"),
        "datasets": meta.get("datasets", []),
        "summary": syn["summary"], "claims": merged, "data_code_checks": checks, "problems": problems,
        "questions": syn.get("questions", questions)[:8], "recommendation": syn["recommendation"], "confidence": syn["confidence"],
        "recommendation_rationale": syn.get("recommendation_rationale", ""), "skeptic": challenges,
        "study_type": meta.get("study_type"), "appraisal": appr, "appraisal_score": appraisal.appraisal_score(appr),
        "reproducibility": repro,
        "provenance": appraisal.provenance(ctx, len(reports), sum(bool(r.get("incomplete")) for r in reports), t0),
        "run": {"model": ctx.llm.name, "budget": ctx.budget.report(), "citations": stats, "seconds": round(time.time() - t0, 1),
                "agents": [r.get("workers") for r in reports]},
    }
    dossier.write(ctx, d)
    log.emit("pipeline", "dossier", msg=f"{pid}: {d['recommendation']}", seconds=d["run"]["seconds"], usd=d["run"]["budget"]["usd"])
    return d


def maybe_embed(ctx):
    # gemini embeddings are optional; the hashed ones are fine for one paper
    if not (ctx.llm.enabled and env("VERIPAPER_USE_GEMINI_EMBED", "0") == "1"):
        return
    man = json.loads((ctx.derived / "index" / "manifest.json").read_text())
    if man["embedder"].startswith("gemini"):
        return
    rows = [json.loads(l) for l in (ctx.derived / "index" / "meta.jsonl").read_text().splitlines()]
    vecs = ctx.llm.embed([r["text"] for r in rows])
    core.index_set(ctx.derived, "gemini:" + env("VERIPAPER_MODEL_EMBED", "text-embedding-004"), list(zip([r["id"] for r in rows], vecs)))


def auto_data_checks(ctx):
    tables = list((ctx.derived / "tables").glob("*.csv"))
    out = []
    if not tables:
        return [{"item": "Supplied data", "status": "not_run", "detail": "No data tables were supplied with this paper.", "evidence": [], "agent": "auto"}]
    res = core.worker(ctx.run_dir / "workers", "python", LOADER, inputs=[str(t) for t in tables], purpose="load every supplied table", wid="auto_loader")
    try:
        loaded = json.loads(res["stdout"].strip().splitlines()[-1])
    except Exception:
        return [{"item": "Supplied data", "status": "failed", "detail": f"loader failed: {res['stderr'][-300:]}", "worker_id": res["id"], "evidence": [], "agent": "auto"}]
    for t in loaded:
        out.append({"item": f"Table readable: {t['file']}", "status": "verified",
                    "detail": f"{t['rows']} rows × {t['cols']} cols parsed ({t['numeric_cells']} numeric cells). Readability only, not a reproduction.",
                    "worker_id": res["id"], "evidence": [], "agent": "auto"})
    binaries = [f for f in ctx.inventory["files"] if f["kind"] == "binary"]
    for b in binaries:
        out.append({"item": f"Binary data: {b['path']}", "status": "not_run", "detail": "Format not parsed natively (e.g. R .rda); needs an R worker.",
                    "evidence": [], "agent": "auto"})
    return out


COLLECTION_PROMPT = """You are writing the collection-level summary of a peer review of {n} papers.
For each paper you get its claims+verdicts, datasets and recommendation.
{papers}

Return JSON: {{"overview": str, "conflicts": [{{"papers": [str], "description": str}}],
 "shared_data": [{{"papers": [str], "dataset": str, "note": str}}],
 "further_evidence": [str], "notes": str}}
Only report conflicts/shared data that follow from the material above; say so if there are none."""


def collection_summary(dossiers, out_dir, workspace, log):
    from .llm import LLM, Budget

    llm = LLM(Budget(), Path(workspace) / "cache" / "llm")
    brief = "\n\n".join(
        f"## {d['paper_id']} — {d['title']} ({d.get('field')})\nDatasets: {', '.join(d.get('datasets') or []) or 'n/a'}\n"
        f"Recommendation: {d['recommendation']} ({d['confidence']})\n" + "\n".join(f"- [{c['id']}] {c['text'][:200]} → {c['verdict']}" for c in d["claims"])
        for d in dossiers)
    r = None
    if llm.enabled:
        try:
            r = llm.json(COLLECTION_PROMPT.format(n=len(dossiers), papers=brief), tier="reasoning")
        except Exception as e:  # the per-paper dossiers are already written; don't lose the table over this
            log.emit("pipeline", "collection.error", msg=str(e)[:300])

    L = ["# Collection summary", "", "| Paper | Claims | Verified | Contradicted | Cannot be assessed | Recommendation |", "|---|---|---|---|---|---|"]
    for d in dossiers:
        v = [c["verdict"] for c in d["claims"]]
        L.append(f"| {d['paper_id']} | {len(v)} | {v.count('Verified')} | {v.count('Contradicted')} | {v.count('Cannot be assessed')} | {d['recommendation']} ({d['confidence']}) |")
    L.append("")
    if r:
        L += ["## Overview", "", r.get("overview", ""), "", "## Conflicting findings", ""]
        L += [f"- {', '.join(c['papers'])}: {c['description']}" for c in r.get("conflicts", [])] or ["- none identified"]
        L += ["", "## Studies sharing data", ""]
        L += [f"- {', '.join(s['papers'])} — {s['dataset']}: {s.get('note', '')}" for s in r.get("shared_data", [])] or ["- none identified"]
        L += ["", "## Further evidence needed", ""] + [f"- {x}" for x in r.get("further_evidence", [])]
    else:
        L += ["## Note", "", "Offline mode: cross-paper conflicts were not assessed (needs the reasoning model).", ""]
        L += ["## Datasets reported per paper", ""] + [f"- {d['paper_id']}: {', '.join(d.get('datasets') or []) or 'not extracted'}" for d in dossiers]
    L += ["", "## Run", ""]
    total_s = sum(d["run"]["seconds"] for d in dossiers)
    total_usd = sum(d["run"]["budget"]["usd"] for d in dossiers)
    L.append(f"{len(dossiers)} papers · {total_s:.0f}s total ({total_s / max(len(dossiers), 1):.0f}s/paper) · ${total_usd:.3f} total")
    L += ["", "<sub>VeriPaper — Daniel Valdez</sub>", ""]
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "collection_summary.md").write_text("\n".join(L))
    (Path(out_dir) / "collection_summary.json").write_text(json.dumps({"llm": r, "papers": [d["paper_id"] for d in dossiers]}, indent=2))
    log.emit("pipeline", "collection", msg=f"{len(dossiers)} papers summarized")


def review_collection(input_dir, out_dir, workspace):
    workspace = Path(workspace)
    out_dir = Path(out_dir)
    papers = collection_papers(input_dir)
    if not papers:
        raise SystemExit(f"no papers found in {input_dir}")
    log_path = out_dir / "events.jsonl"
    log = EventLog(log_path)
    log.emit("pipeline", "collection.start", msg=f"{len(papers)} papers")
    derived_root = workspace / "derived"

    def one(p):
        try:
            return review_paper(p, derived_root, out_dir, log_path, workspace)
        except Exception as e:
            log.emit("pipeline", "paper.error", msg=f"{p.name}: {e}")
            traceback.print_exc()
            return None

    with ThreadPoolExecutor(max_workers=env_num("VERIPAPER_PARALLEL_PAPERS", 2)) as pool:
        dossiers = [d for d in pool.map(one, papers) if d]
    collection_summary(dossiers, out_dir, workspace, log)
    return dossiers


def review_project(project_dir):
    """Called by the API server: <project>/files/<paper> → runs/<paper>."""
    project_dir = Path(project_dir)
    ws = Path(env("VERIPAPER_WORKSPACE", "./workspace"))
    log_path = project_dir / "events.jsonl"
    log = EventLog(log_path)
    meta = json.loads((project_dir / "project.json").read_text())
    log.emit("pipeline", "project.start", msg=meta.get("name"))
    papers = sorted(p for p in (project_dir / "files").iterdir() if p.is_dir())
    dossiers = []
    for p in papers:
        try:
            dossiers.append(review_paper(p, project_dir / "derived", project_dir / "runs", log_path, ws))
        except Exception as e:
            log.emit("pipeline", "paper.error", msg=f"{p.name}: {e}")
    collection_summary(dossiers, project_dir / "runs", ws, log)
    log.emit("pipeline", "project.done", msg=f"{len(dossiers)} dossiers")
