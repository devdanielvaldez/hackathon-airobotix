# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# The orchestrator reads the inventory, pulls out the main claims, decides
# which specialist agents this paper actually needs (no data → no data agent,
# no code → no code agent…) and hands each one its claims.

import re

from ..config import env_num
from ..context import PaperContext

# Specialists the orchestrator can spawn. It may also invent a custom one
# (e.g. a domain expert) when the field calls for it.
CATALOG = {
    "methods_reviewer": "an expert methodologist. Check study design, sample size, controls, confounding, multiple testing, selection bias and whether the methods can support the claims.",
    "stats_reproducer": "a biostatistician. Recompute reported statistics (p-values, CIs, AUC/C-statistics, odds ratios, sensitivities, frequencies) from the numbers given and from the supplied tables, using run_python.",
    "data_auditor": "a data auditor. Load the supplied data tables, check they match the paper's tables/figures cell by cell, look for inconsistencies, impossible values and denominators that don't add up.",
    "code_reproducer": "a research software engineer. Read the supplied code, run what can be run, and compare its outputs with the reported results.",
    "figure_checker": "a figure/table consistency checker. Compare numbers between text, tables, figure captions and the extracted figures; flag mismatches.",
    "literature_scout": "a literature analyst. Using PubMed/OpenAlex find errata, retractions, replications or contradictions of the main claims and other studies that reuse the same cohort/data.",
}

CLAIMS_PROMPT = """From this scientific paper, extract its MAIN claims (the 3-8 key conclusions a reviewer must check), numbered.
For each claim give the exact place it is stated and a short verbatim quote from that place.
Also give: the field, study type, the paper title/DOI if visible, and what datasets/cohorts it uses.

Return JSON:
{"title": str, "doi": str|null, "field": str, "study_type": str, "datasets": [str],
 "claims": [{"id": int, "text": str, "type": "quantitative|qualitative|methodological",
             "file": str, "page": int, "section": str|null, "quote": str}]}

Files:
{files}

Tables and figures:
{captions}

Paper text (first pages, with page markers):
{text}"""

PLAN_PROMPT = """You are the orchestrator of a paper review. Choose the specialist agents this paper needs (max {max_agents}),
and assign claims to each. Available: {catalog}
You may add ONE custom agent {{"name": "domain_expert_<field>", "role": "..."}} if the field needs domain expertise.
Only use data_auditor/stats_reproducer when data tables are supplied or numbers allow recomputation; code_reproducer only if code is supplied.

Paper: {paper_id}  field: {field}  study type: {study_type}
Files:
{files}
Claims:
{claims}

Return JSON: {{"agents": [{{"name": str, "role": str|null, "claims": [int], "focus": str}}], "reason": str}}"""


def paper_text(ctx: PaperContext, max_chars=24000):
    main = next((f for f in ctx.inventory["files"] if f["kind"] == "paper"), None)
    if not main:
        main = next((f for f in ctx.inventory["files"] if f["kind"] == "supplement"), None)
    if not main:
        return "", None
    out, n = [], 0
    for p in range(1, (main.get("pages") or 0) + 1):
        t = ctx.page_text(main["path"], p) or ""
        out.append(f"\n=== {main['path']} page {p} ===\n{t}")
        n += len(t)
        if n > max_chars:
            break
    return "".join(out)[:max_chars], main["path"]


def extract_claims(ctx: PaperContext):
    text, main = paper_text(ctx)
    try:
        r = _claims_call(ctx, text)
    except Exception as e:  # model down or out of quota: located-but-unjudged beats no dossier
        ctx.log.emit("orchestrator", "claims.error", msg=str(e)[:200])
        r = None
    if r is None or not r.get("claims"):
        return offline_claims(ctx, main)
    for c in r.get("claims", []):
        c["cite"] = f"{c.get('file')} p.{c.get('page')}"
    return r


def _claims_call(ctx, text):
    return ctx.llm.json(
        CLAIMS_PROMPT.replace("{files}", ctx.files_brief()).replace("{captions}", ctx.captions_brief()[:4000]).replace("{text}", text),
        tier="reasoning", reserve=True,
    )


# Sentences that usually carry a paper's conclusions
CLAIM_HINT = re.compile(
    r"\b(we (show|found|report|demonstrate|identif|observed)|results? (show|indicate|suggest)|was associated|were associated|"
    r"significantly|increased|decreased|improv|predict|sensitivity|specificity|odds ratio|hazard ratio|P\s?[<=]|conclusion)",
    re.I,
)


# page furniture that looks like prose: journal headers, author lists, footers
JUNK = re.compile(r"\bVol\.|\bpp\.|Proc\.|www\.|copyright|©|doi:|downloaded from|[A-Z]{3,}\s+[A-Z]\.\s", re.I)


def offline_claims(ctx: PaperContext, main):
    """No LLM: take conclusion-looking sentences from the first two pages.
    These are located verbatim, so the citation is real even if crude."""
    claims = []
    if main:
        for page in (1, 2):
            t = (ctx.page_text(main, page) or "").replace("\n", " ")
            for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", t):
                s = s.strip()
                if 60 < len(s) < 400 and CLAIM_HINT.search(s) and not JUNK.search(s) and not any(s[:50] in c["text"] for c in claims):
                    claims.append({"id": len(claims) + 1, "text": s, "type": "quantitative" if re.search(r"\d", s) else "qualitative",
                                   "file": main, "page": page, "section": None, "quote": s[:200], "cite": f"{main} p.{page}"})
                if len(claims) >= 6:
                    break
            if len(claims) >= 6:
                break
    return {"title": ctx.paper_id, "doi": None, "field": "unknown", "study_type": "unknown", "datasets": [], "claims": claims, "offline": True}


def plan_agents(ctx: PaperContext, meta):
    max_agents = env_num("VERIPAPER_MAX_AGENTS", 6)
    claims = meta["claims"]
    has_data = any(f["kind"] == "table" for f in ctx.inventory["files"])
    has_code = any(f["kind"] == "code" for f in ctx.inventory["files"])
    try:
        r = _plan_call(ctx, meta, max_agents, claims)
    except Exception as e:
        ctx.log.emit("orchestrator", "plan.error", msg=str(e)[:200])
        r = None
    if r and r.get("agents"):
        plan = r["agents"][:max_agents]
    else:
        # deterministic default plan
        ids = [c["id"] for c in claims]
        plan = [{"name": "methods_reviewer", "claims": ids, "focus": "design and validity of every main claim"}]
        if has_data:
            plan.append({"name": "data_auditor", "claims": ids, "focus": "supplied data vs reported numbers"})
            plan.append({"name": "stats_reproducer", "claims": [c["id"] for c in claims if c.get("type") == "quantitative"] or ids,
                         "focus": "recompute the reported statistics"})
        if has_code:
            plan.append({"name": "code_reproducer", "claims": ids, "focus": "run the supplied code"})
        plan.append({"name": "literature_scout", "claims": ids, "focus": "errata, retractions, replications, shared cohorts"})
        plan = plan[:max_agents]
    for a in plan:
        a["role"] = a.get("role") or CATALOG.get(a["name"], "a careful scientific reviewer.")
    ctx.log.emit("orchestrator", "plan", agents=[a["name"] for a in plan], reason=(r or {}).get("reason", "default plan"))
    return plan


def _plan_call(ctx, meta, max_agents, claims):
    return ctx.llm.json(
        PLAN_PROMPT.format(
            max_agents=max_agents, catalog="; ".join(f"{k}: {v}" for k, v in CATALOG.items()), paper_id=ctx.paper_id,
            field=meta.get("field"), study_type=meta.get("study_type"), files=ctx.files_brief(),
            claims="\n".join(f"[{c['id']}] {c['text']}" for c in claims),
        ),
        tier="fast",
    )
