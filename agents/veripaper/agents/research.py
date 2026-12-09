# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Second-pass research flows that run after the specialists:
#
#   gap round   claims every agent left as "Cannot be assessed" while the
#               paper does ship data/code get one targeted follow-up agent,
#               told why the first pass failed.
#   skeptic     one cross-examination call per paper. For every strong
#               verdict it gets the claim, the verdict, the surviving quotes
#               and fresh search hits, and argues the other side. It can only
#               weaken a verdict (lower confidence, or send it back to
#               "Cannot be assessed"), never strengthen one.
#
# Both are budget-gated: they only run while the paper has budget left.

from .. import core
from ..config import env_num
from ..llm import BudgetExceeded
from .base import Agent

GAP_ROLE = ("a senior reviewer closing gaps left by the first review pass. Earlier agents could not assess these claims; "
            "find a different route (another table, a recomputation with run_python, a figure, the supplement) and "
            "only answer Verified/Contradicted if you reach real, quotable evidence.")

DOWN = {"high": "medium", "medium": "low", "low": "low"}


def _has_material(ctx):
    kinds = {f["kind"] for f in ctx.inventory["files"]}
    return bool(kinds & {"table", "code", "supplement"})


def gap_round(ctx, claims, merged):
    """Returns extra agent reports (possibly empty)."""
    if not ctx.llm.enabled or ctx.budget.fraction_used() > env_num("VERIPAPER_GAP_ROUND_UNDER", 0.6):
        return []
    open_ = [c for c in merged if c["verdict"] == "Cannot be assessed"]
    if not open_ or not (_has_material(ctx) or any(c.get("type") == "quantitative" for c in open_)):
        return []
    why = "\n".join(f"[{c['id']}] " + " | ".join(f"{a.get('agent')}: {(a.get('rationale') or '')[:160]}" for a in c["assessments"]) or "no attempt"
                    for c in open_)
    ctx.log.emit("orchestrator", "gap_round", msg=f"{len(open_)} open claims", claims=[c["id"] for c in open_])
    by_id = {c["id"]: c for c in claims}
    agent = Agent(ctx, "gap_closer", GAP_ROLE, [by_id[c["id"]] for c in open_],
                  focus="Why the first pass could not assess these:\n" + why,
                  max_steps=env_num("VERIPAPER_GAP_MAX_STEPS", 6))
    try:
        return [agent.run()]
    except Exception as e:
        ctx.log.emit("orchestrator", "agent.error", msg=f"gap_closer: {str(e)[:200]}")
        return []


SKEPTIC_PROMPT = """You are the skeptic on a peer-review panel for paper {paper_id}. Other reviewers reached the verdicts below.
For EACH claim, argue the other side: does the cited evidence really establish the verdict, or is it
circular (quoting the claim itself), off-target, underpowered, or contradicted by the extra passages?
Be fair: if the verdict holds, say so.

{items}

Return JSON: {{"reviews": [{{"claim_id": int, "holds": bool, "issue": str|null,
  "suggested_verdict": "Verified|Contradicted|Cannot be assessed"}}]}}"""


def skeptic(ctx, merged):
    """Cross-examines strong verdicts in place. Returns a short log."""
    strong = [c for c in merged if c["verdict"] != "Cannot be assessed"]
    if not ctx.llm.enabled or not strong or not ctx.budget.remaining_ok():
        return []
    blocks = []
    for c in strong:
        ev = [e for a in c["assessments"] if a["verdict"] == c["verdict"] for e in a.get("evidence", [])][:4]
        try:
            hits = core.search(ctx.derived, c["text"], k=3)
        except Exception:
            hits = []
        blocks.append(
            f"## Claim {c['id']}: {c['text']}\nVerdict: {c['verdict']} ({c['confidence']})\n"
            f"Rationale: {' / '.join((a.get('rationale') or '')[:300] for a in c['assessments'] if a['verdict'] == c['verdict'])}\n"
            "Evidence quotes:\n" + ("\n".join(f"- [{e.get('file')} p.{e.get('page')}] {e.get('quote')}" for e in ev) or "- none") +
            "\nExtra passages:\n" + "\n".join(f"- {h['cite']}: {h['text'][:400]}" for h in hits))
    try:
        r = ctx.llm.json(SKEPTIC_PROMPT.format(paper_id=ctx.paper_id, items="\n\n".join(blocks)), tier="reasoning")
    except (BudgetExceeded, RuntimeError) as e:
        ctx.log.emit("skeptic", "skipped", msg=str(e)[:200])
        return []
    by_id = {c["id"]: c for c in merged}
    out = []
    for rv in (r or {}).get("reviews", []):
        c = by_id.get(rv.get("claim_id"))
        if not c or c["verdict"] == "Cannot be assessed" or rv.get("holds", True):
            continue
        before = f"{c['verdict']} ({c['confidence']})"
        if rv.get("suggested_verdict") == "Cannot be assessed" and c["confidence"] == "low":
            c["verdict"] = "Cannot be assessed"
        else:
            c["confidence"] = DOWN.get(c["confidence"], "low")
        c["challenge"] = {"issue": rv.get("issue"), "suggested_verdict": rv.get("suggested_verdict"), "before": before}
        out.append({"claim_id": c["id"], "before": before, "after": f"{c['verdict']} ({c['confidence']})", "issue": rv.get("issue")})
    ctx.log.emit("skeptic", "done", msg=f"{len(strong)} verdicts examined, {len(out)} weakened")
    return out
