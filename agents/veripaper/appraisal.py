# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# The scientific layer of the dossier:
#   - methods appraisal against the reporting guideline that fits the study
#     type (CONSORT, STROBE/STREGA, STARD, ARRIVE, PRISMA, or a generic set
#     for omics), plus a risk-of-bias judgement per domain
#   - certainty of evidence per claim, GRADE-style, computed deterministically
#     from what actually survived verification (reproduction, verified quotes,
#     disagreement, the skeptic)
#   - reproducibility status of the paper as a whole
#   - provenance: which provider/model did what, tokens, cost, time
#
# The appraisal is the only LLM call here; every quote it returns goes through
# the same citation verifier as the agents' findings.

import re
import time

from .agents.orchestrator import paper_text

VERSION = "0.3.0"

GUIDELINES = {
    "CONSORT": ("randomized controlled trials", [
        "Trial design and randomisation method", "Allocation concealment", "Blinding of participants/assessors",
        "Pre-specified primary outcome", "Sample size calculation", "Participant flow and losses to follow-up",
        "Intention-to-treat analysis", "Effect sizes with confidence intervals", "Harms reported", "Trial registration"]),
    "STREGA": ("genetic association studies (STROBE extension)", [
        "Case and control definitions", "Source population and selection of participants", "Genotyping method and quality control",
        "Hardy-Weinberg equilibrium assessed", "Population stratification / ancestry addressed", "Sample size and power",
        "Statistical methods and multiple-testing correction", "Effect sizes with confidence intervals", "Replication cohort", "Missing data handling"]),
    "STROBE": ("observational studies (cohort, case-control, cross-sectional)", [
        "Study design stated", "Setting, dates and eligibility criteria", "Exposure and outcome definitions",
        "Sources of bias addressed", "Sample size justification", "Confounders and adjustment", "Missing data handling",
        "Effect sizes with confidence intervals", "Sensitivity analyses", "Generalisability discussed"]),
    "STARD": ("diagnostic / prognostic accuracy studies", [
        "Index test described in detail", "Reference standard and its rationale", "Participant recruitment and spectrum",
        "Blinding of test readers", "Pre-specified test thresholds", "2x2 table or accuracy estimates with CIs",
        "Independent validation set", "Indeterminate results handling", "Sample size rationale", "Intended clinical use"]),
    "ARRIVE": ("animal / in vitro experimental studies", [
        "Experimental unit and group sizes", "Randomisation", "Blinding", "Inclusion/exclusion criteria",
        "Replicates (biological vs technical)", "Statistical methods per experiment", "Controls described",
        "Reagents and assay conditions", "Raw data / image availability", "Effect sizes with variability"]),
    "PRISMA": ("systematic reviews and meta-analyses", [
        "Protocol / registration", "Search strategy", "Eligibility criteria", "Study selection flow", "Risk-of-bias assessment of included studies",
        "Synthesis method", "Heterogeneity assessment", "Publication bias assessment", "Certainty of evidence", "Funding"]),
    "OMICS": ("high-throughput omics / sequencing studies (MINSEQE-style)", [
        "Sample description and metadata", "Library preparation and sequencing platform", "Raw data deposited (accession)",
        "Processing pipeline and software versions", "Quality control and filtering criteria", "Normalisation and batch-effect handling",
        "Statistical model for differential analysis", "Multiple-testing correction", "Independent validation", "Code availability"]),
}

ROB_DOMAINS = ["selection", "measurement", "confounding", "missing_data", "selective_reporting"]


def pick_guideline(study_type, field="", text=""):
    s = f"{study_type} {field}".lower()
    t = text.lower()[:20000]
    if re.search(r"meta-analys|systematic review", s):
        return "PRISMA"
    if re.search(r"random", s) and re.search(r"trial", s):
        return "CONSORT"
    if re.search(r"diagnos|prognos|biomarker|screening|accuracy|detection", s):
        return "STARD"
    if re.search(r"single.cell|rna-seq|sequencing|transcriptom|genomic|omics|exome", s):
        return "OMICS"
    if re.search(r"genetic association|allele|genotyp|polymorphism|gwas", s + " " + t[:6000]):
        return "STREGA"
    if re.search(r"in vitro|animal|mouse|mice|rat\b|biochemi|binding assay", s):
        return "ARRIVE"
    return "STROBE"


APPRAISAL_PROMPT = """You are a methodologist appraising a scientific paper against the {name} reporting guideline ({scope}).
Paper: {paper_id} — {title}. Study type: {study_type}. Field: {field}.

For EACH checklist item decide: "reported" | "partially" | "not_reported" | "unclear", with a one-sentence note.
When an item is reported, cite where with a SHORT VERBATIM quote (5-25 words) from the text below and its file/page.
Then judge risk of bias per domain (low | some_concerns | high | unclear) with a rationale grounded in the text.
Finally list the main threats to validity (max 5). Do NOT invent content: if it is not in the text, it is not reported.

Checklist items:
{items}

Risk-of-bias domains: {domains}

Return JSON:
{{"items": [{{"item": str, "status": str, "note": str, "evidence": [{{"file": str, "page": int, "quote": str}}]}}],
  "risk_of_bias": [{{"domain": str, "judgement": str, "rationale": str, "evidence": [{{"file": str, "page": int, "quote": str}}]}}],
  "threats_to_validity": [str]}}

Paper text (page-marked):
{text}"""


def appraise(ctx, meta):
    """Returns the appraisal dict (with evidence still unverified), or None offline."""
    text, _ = paper_text(ctx, max_chars=30000)
    g = pick_guideline(meta.get("study_type", ""), meta.get("field", ""), text)
    scope, items = GUIDELINES[g]
    base = {"guideline": g, "scope": scope}
    if not ctx.llm.enabled:
        return {**base, "items": [{"item": i, "status": "unclear", "note": "Not appraised offline.", "evidence": []} for i in items],
                "risk_of_bias": [], "threats_to_validity": [], "offline": True}
    try:
        r = ctx.llm.json(APPRAISAL_PROMPT.format(
            name=g, scope=scope, paper_id=ctx.paper_id, title=meta.get("title"), study_type=meta.get("study_type"),
            field=meta.get("field"), items="\n".join(f"- {i}" for i in items), domains=", ".join(ROB_DOMAINS), text=text),
            tier="reasoning", reserve=True)
    except Exception as e:
        ctx.log.emit("appraisal", "error", msg=str(e)[:200])
        return {**base, "items": [], "risk_of_bias": [], "threats_to_validity": [], "error": str(e)[:200]}
    ctx.log.emit("appraisal", "done", msg=f"{g}: {len((r or {}).get('items', []))} items")
    return {**base, "items": (r or {}).get("items", []), "risk_of_bias": (r or {}).get("risk_of_bias", []),
            "threats_to_validity": (r or {}).get("threats_to_validity", [])}


def appraisal_score(a):
    items = a.get("items") or []
    if not items or a.get("offline"):
        return None
    w = {"reported": 1, "partially": 0.5}
    return round(100 * sum(w.get(i.get("status"), 0) for i in items) / len(items))


# ---- certainty of evidence (GRADE-like, deterministic) ----

LEVELS = ["very low", "low", "moderate", "high"]


def certainty(claim):
    """How much the dossier's verdict on a claim can be trusted, with reasons.
    Starts from what supports the verdict and is downgraded for the usual
    GRADE-style concerns translated to a review setting."""
    v = claim["verdict"]
    if v == "Cannot be assessed":
        return {"level": "insufficient", "reasons": ["No verified evidence either way."]}
    support = [a for a in claim["assessments"] if a["verdict"] == v]
    quotes = sum(len(a.get("evidence") or []) for a in support)
    reproduced = any(a.get("worker_id") or a.get("reproduction") for a in support)
    reasons = []
    lvl = 3 if reproduced else 2
    reasons.append("independently recomputed in a sandbox worker" if reproduced else "based on reported text, not recomputed")
    if quotes < 2:
        lvl -= 1
        reasons.append(f"only {quotes} verified citation(s)")
    if claim.get("agents_disagree"):
        lvl -= 1
        reasons.append("reviewers disagreed (inconsistency)")
    if claim.get("challenge"):
        lvl -= 1
        reasons.append("weakened by the skeptic review")
    if claim.get("confidence") == "low":
        lvl -= 1
        reasons.append("low reviewer confidence")
    return {"level": LEVELS[max(lvl, 0)], "reasons": reasons}


def reproducibility(checks, reports):
    v = sum(c.get("status") == "verified" for c in checks)
    f = sum(c.get("status") == "failed" for c in checks)
    n = sum(c.get("status") == "not_run" for c in checks)
    workers = sum(len(r.get("workers") or []) for r in reports)
    repro = [c for c in checks if c.get("worker_id") and c.get("agent") not in ("auto", "statcheck", "crosscheck")]
    if not checks:
        status = "not attempted"
    elif f and not v:
        status = "not reproduced"
    elif f or n:
        status = "partially reproduced"
    else:
        status = "reproduced"
    return {"status": status, "verified": v, "failed": f, "not_run": n, "sandbox_runs": workers, "agent_reproductions": len(repro)}


# ---- provenance ----

def provenance(ctx, n_agents, incomplete, t0):
    b = ctx.budget.report()
    models = b.get("by_model", {})
    used = sorted({("Ollama (local)" if m.startswith("ollama:") else "Google Gemini" if m.startswith("gemini") else "unknown (legacy cache)") for m in models})
    if not ctx.llm.enabled and not used:
        provider = "offline (deterministic heuristics only)"
    elif not used:
        provider = "none"
    else:
        provider = " + ".join(used)
    limits = []
    if b["cache_hits"]:
        limits.append(f"{b['cache_hits']} model answers were reused from the on-disk cache of an identical earlier request (same prompt, same model).")
    if not ctx.llm.enabled:
        limits.append("No language model was available: claims were located but not judged.")
    if b.get("local_fallback"):
        limits.append("Part or all of this review ran on a local Ollama model, which is weaker than the cloud model; "
                      "verdicts rest on machine-verified quotes, but judgement quality may be lower.")
    if incomplete:
        limits.append(f"{incomplete} of {n_agents} agents did not finish (step or budget limit); their claims may be under-assessed.")
    if ctx.budget.fraction_used() >= 1:
        limits.append("The per-paper budget was exhausted; later steps ran on the reserve.")
    return {
        "provider": provider,
        "models": {m: v for m, v in models.items()},
        "configured": ctx.llm.name,
        "calls": b["calls"], "cache_hits": b["cache_hits"], "retries": b["retries"], "fallbacks": b["fallbacks"],
        "tokens_in": b["tokens_in"], "tokens_out": b["tokens_out"], "usd": b["usd"], "usd_is_estimate": True,
        "seconds": round(time.time() - t0, 1),
        "date": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "software": f"VeriPaper {VERSION}",
        "limitations": limits,
    }


def calibrate(rec, conf, merged, appr, repro):
    """Deterministic guard on the model's recommendation: a paper whose main
    claims could not all be checked, whose reporting is incomplete or whose
    numbers failed a reproduction cannot be accepted outright, and confidence
    cannot exceed what the evidence supports. Returns (rec, conf, notes)."""
    order = ["Accept", "Minor revision", "Major revision", "Reject"]
    notes = []
    if rec not in order:
        return rec, conf, notes
    floor = 0
    score = appraisal_score(appr)
    rob_high = [r.get("domain") for r in (appr.get("risk_of_bias") or []) if r.get("judgement") == "high"]
    open_ = sum(c["verdict"] == "Cannot be assessed" for c in merged)
    contra = sum(c["verdict"] == "Contradicted" for c in merged)
    if repro.get("failed"):
        floor = max(floor, 1)
        notes.append(f"{repro['failed']} data/statistics check(s) failed")
    if score is not None and score < 50:
        floor = max(floor, 1)
        notes.append(f"reporting completeness against {appr.get('guideline')} is {score}%")
    if rob_high:
        floor = max(floor, 2)
        notes.append("high risk of bias in: " + ", ".join(rob_high))
    if contra:
        floor = max(floor, 2)
        notes.append(f"{contra} main claim(s) contradicted")
    if open_:
        notes.append(f"{open_} of {len(merged)} main claims could not be assessed")
    if order.index(rec) < floor:
        rec = order[floor]
    if conf == "high" and (open_ or notes):
        conf = "medium"
    if merged and open_ > len(merged) / 2:
        conf = "low"
    return rec, conf, notes
