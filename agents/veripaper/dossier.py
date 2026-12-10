# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Turns the agents' raw reports into the final dossier:
#   1. check every citation against the indexed source (Rust verifier)
#   2. drop invented ones, fix the ones pointing at the wrong page
#   3. merge verdicts per claim (a verdict with no surviving evidence is
#      downgraded to "Cannot be assessed")
#   4. write the summary / recommendation and render markdown + json

import json
import re

from . import core
from .appraisal import appraisal_score

VERDICTS = ("Verified", "Contradicted", "Cannot be assessed")
RECS = ("Accept", "Minor revision", "Major revision", "Reject")
CONF_W = {"high": 3, "medium": 2, "low": 1}


def cite(paper_id, e):
    s = f"{paper_id} | {e.get('file')}"
    if e.get("page"):
        s += f" p.{e['page']}"
    if e.get("section"):
        s += f" §{e['section']}"
    if e.get("label"):
        s += f" {e['label']}"
    a, b = e.get("row_start"), e.get("row_end")
    if a:
        s += f" rows {a}-{b}" if b and b != a else f" row {a}"
    a, b = e.get("line_start"), e.get("line_end")
    if a:
        s += f" L{a}-L{b}" if b and b != a else f" L{a}"
    return f"[{s}]"


def verify_evidence(ctx, items_with_evidence):
    """Mutates evidence lists in place. Returns stats for the run report."""
    reqs, refs = [], []
    for i, item in enumerate(items_with_evidence):
        for j, e in enumerate(item.get("evidence") or []):
            if not e.get("file") or not e.get("quote"):
                continue
            loc = {"paper_id": ctx.paper_id, "file": e["file"]}
            for k in ("page", "section", "label", "row_start", "row_end", "line_start", "line_end"):
                if e.get(k) not in (None, ""):
                    loc[k] = e[k]
            # verifier matches on page/rows/lines; section/label are display only
            reqs.append({"id": f"{i}:{j}", "loc": loc, "quote": str(e["quote"])})
            refs.append((i, j))
    results = {r["id"]: r for r in (core.verify(ctx.derived, reqs) if reqs else [])}

    stats = {"checked": len(reqs), "exact": 0, "fuzzy": 0, "moved": 0, "rejected": 0}
    rejected = []
    for i, item in enumerate(items_with_evidence):
        kept = []
        for j, e in enumerate(item.get("evidence") or []):
            r = results.get(f"{i}:{j}")
            if r is None:
                rejected.append({"evidence": e, "why": "missing file or quote"})
                stats["rejected"] += 1
                continue
            st = r["status"]
            if st in ("exact", "fuzzy"):
                e["verified"] = st
                kept.append(e)
            elif st == "moved":
                c = r["corrected"]
                e.update({k: c.get(k) for k in ("file", "page", "section", "label", "row_start", "row_end", "line_start", "line_end")})
                e["verified"] = "relocated"
                kept.append(e)
            else:
                rejected.append({"evidence": e, "why": "quote not found in source"})
            stats["exact" if st == "exact" else "fuzzy" if st == "fuzzy" else "moved" if st == "moved" else "rejected"] += 1
        item["evidence"] = kept
    return stats, rejected


def merge_claims(claims, reports):
    by_claim = {c["id"]: [] for c in claims}
    for rep in reports:
        for a in rep.get("assessments", []) or []:
            if a.get("claim_id") in by_claim:
                by_claim[a["claim_id"]].append(a)

    merged = []
    for c in claims:
        assess = by_claim[c["id"]]
        for a in assess:
            if a.get("verdict") not in VERDICTS:
                a["verdict"] = "Cannot be assessed"
            # a strong verdict needs at least one evidence item that survived verification
            if a["verdict"] != "Cannot be assessed" and not a.get("evidence"):
                a["rationale"] = f"(downgraded: no verifiable evidence) {a.get('rationale', '')}"
                a["verdict"] = "Cannot be assessed"
                a["confidence"] = "low"
        strong = [a for a in assess if a["verdict"] != "Cannot be assessed"]
        if strong:
            # highest confidence wins; on a tie we side with Contradicted (conservative)
            best = max(strong, key=lambda a: (CONF_W.get(a.get("confidence"), 1), a["verdict"] == "Contradicted"))
            verdict, conf = best["verdict"], best.get("confidence", "medium")
            disagree = len({a["verdict"] for a in strong}) > 1
        else:
            verdict, conf, disagree = "Cannot be assessed", "low", False
        merged.append({**c, "verdict": verdict, "confidence": conf, "agents_disagree": disagree, "assessments": assess})
    return merged


def _nums(t):
    return set(re.findall(r"\d*\.\d+|\d{2,}", t or ""))


def attach_related_checks(merged, auto):
    """Link automatic stat checks to claims that quote the same numbers.
    They are shown as context; they don't change the verdict on their own
    (an inconsistent test statistic is a reporting problem, not proof that
    the claim is false)."""
    for c in merged:
        cn = _nums(c.get("text")) | _nums(c.get("quote"))
        c["related_checks"] = [
            {"status": a["status"], "detail": a["detail"], "evidence": a["evidence"]}
            for a in auto if a["agent"] == "statcheck" and len(cn & _nums(a["evidence"][0]["quote"] if a["evidence"] else "")) >= 2
        ]


SYNTH_PROMPT = """Write the final part of a peer-review dossier for paper {paper_id} ("{title}").
Claims with verified verdicts:
{claims}
Data/code checks:
{checks}
Problems and gaps:
{problems}
Candidate questions:
{questions}
Methods appraisal ({guideline}, {score}% of items reported): risk of bias {rob}
Reproducibility: {repro}

Return JSON: {{"summary": str (<=150 words, what the paper claims, neutral),
 "recommendation": "Accept|Minor revision|Major revision|Reject", "confidence": "high|medium|low",
 "recommendation_rationale": str (2-4 sentences tied to the verdicts above),
 "questions": [str] (<=8, specific, deduplicated)}}
The recommendation must follow from the verdicts, the methods appraisal and the reproducibility status;
write as a scientific referee (precise, hedged where evidence is thin, no hype). If most claims could not be assessed, lower the confidence."""


def cap_words(text, n=150):
    words = text.split()
    if len(words) <= n:
        return text
    cut = " ".join(words[:n])
    end = cut.rfind(".")
    return cut[: end + 1] if end > len(cut) // 2 else cut + "…"


def synthesize(ctx, meta, merged, checks, problems, questions, appr=None, repro=None):
    try:
        r = _synth_call(ctx, meta, merged, checks, problems, questions, appr or {}, repro or {})
    except Exception as e:
        # second try: a much shorter prompt on the fast tier (usually a provider
        # switch or a cut response); then a rule-based recommendation
        ctx.log.emit("synthesis", "retry", msg=str(e)[:200])
        try:
            r = ctx.llm.json(SHORT_SYNTH.format(title=meta.get("title") or ctx.paper_id,
                             claims="\n".join(f"[{c['id']}] {c['text'][:200]} → {c['verdict']}" for c in merged)),
                             tier="fast", reserve=True, max_out=2048)
        except Exception as e2:
            ctx.log.emit("synthesis", "error", msg=str(e2)[:200])
            return rule_based(meta, merged, questions, ctx.paper_id, f"{type(e).__name__} / {type(e2).__name__}")
        if not r:
            return rule_based(meta, merged, questions, ctx.paper_id, "empty answer")
    if r is None:
        summ = f"{meta.get('title') or ctx.paper_id}. Main statements extracted from the paper: " + " ".join(c["text"] for c in merged[:3])
        return {"summary": cap_words(summ), "recommendation": "Not determined", "confidence": "none",
                "recommendation_rationale": "Offline mode: no reasoning model was available, so claims were located but not judged. "
                                            "A recommendation would be a guess.", "questions": questions[:8]}
    r["summary"] = cap_words(r.get("summary", ""))
    if r.get("recommendation") not in RECS:
        r["recommendation"] = "Major revision"
        r["confidence"] = "low"
    return r


SHORT_SYNTH = """Paper: "{title}". Claims and the verdicts reached by the review:
{claims}
Return JSON: {{"summary": str (<=150 words, neutral, what the paper claims), "recommendation": "Accept|Minor revision|Major revision|Reject",
 "confidence": "high|medium|low", "recommendation_rationale": str (2-3 sentences tied to the verdicts), "questions": [str] (<=5)}}"""


def rule_based(meta, merged, questions, pid, why):
    """No model could write the synthesis: derive the recommendation from the
    verdicts alone. Deliberately conservative; calibrate() still runs after."""
    v = [c["verdict"] for c in merged]
    contra, open_ = v.count("Contradicted"), v.count("Cannot be assessed")
    if not any(c.get("assessments") for c in merged):
        # nothing was judged: a recommendation would be invented
        return {"summary": cap_words(f"{meta.get('title') or pid}. " + " ".join(c["text"] for c in merged[:3])),
                "recommendation": "Not determined", "confidence": "none",
                "recommendation_rationale": f"No claim could be assessed and the synthesis model failed ({why}); no recommendation is given.",
                "questions": questions[:8], "rule_based": True}
    if contra:
        rec = "Major revision"
    elif not v or open_ > len(v) / 2:
        rec = "Major revision"
    else:
        rec = "Minor revision"
    return {"summary": cap_words(f"{meta.get('title') or pid}. " + " ".join(c["text"] for c in merged[:3])),
            "recommendation": rec, "confidence": "low",
            "recommendation_rationale": f"Rule-based recommendation (the synthesis model failed: {why}). "
                                        f"{v.count('Verified')} verified, {contra} contradicted and {open_} unassessed of {len(v)} main claims.",
            "questions": questions[:8], "rule_based": True}


def _synth_call(ctx, meta, merged, checks, problems, questions, appr, repro):
    return ctx.llm.json(
        SYNTH_PROMPT.format(
            paper_id=ctx.paper_id, title=meta.get("title"),
            claims="\n".join(f"[{c['id']}] {c['text']} → {c['verdict']} ({c['confidence']})" for c in merged),
            checks="\n".join(f"- {x.get('item')}: {x.get('status')} — {x.get('detail', '')[:200]}" for x in checks) or "none",
            problems="\n".join(f"- ({p.get('type')}) {p.get('description', '')[:200]}" for p in problems) or "none",
            questions="\n".join(f"- {q}" for q in questions) or "none",
            guideline=appr.get("guideline", "n/a"), score=appraisal_score(appr) if appr else "n/a",
            rob=", ".join(f"{r.get('domain')}={r.get('judgement')}" for r in appr.get("risk_of_bias") or []) or "not assessed",
            repro=json.dumps(repro) if repro else "n/a",
        ),
        tier="reasoning", reserve=True,
    )


def render_md(d):
    pid = d["paper_id"]
    L = [f"# Review dossier — {d['title']}", "",
         f"`paper_id: {pid}`" + (f" · DOI: {d['doi']}" if d.get("doi") else ""), ""]
    pv = d.get("provenance") or {}
    if pv:
        rp = d.get("reproducibility") or {}
        L += ["| | |", "|---|---|",
              f"| Study type | {d.get('study_type') or 'n/a'} · field: {d.get('field') or 'n/a'} |",
              f"| Reporting guideline | {(d.get('appraisal') or {}).get('guideline', 'n/a')} — completeness {d.get('appraisal_score') if d.get('appraisal_score') is not None else 'n/a'}% |",
              f"| Reproducibility | {rp.get('status', 'n/a')} ({rp.get('verified', 0)} verified · {rp.get('failed', 0)} failed · {rp.get('not_run', 0)} not run · {rp.get('sandbox_runs', 0)} sandbox runs) |",
              f"| Language model | **{pv.get('provider')}** — " + (", ".join(f"{m} ×{v['calls']}" for m, v in pv.get("models", {}).items()) or "no calls") + " |",
              f"| Recommendation | **{d['recommendation']}** (confidence: {d['confidence']}) |", ""]
    L += ["## 1. Summary", "", d["summary"], "", "## 2. Main claims", ""]
    for c in d["claims"]:
        L.append(f"{c['id']}. {c['text']} — stated at {cite(pid, c)}")
    L += ["", "## 3. Evidence check", ""]
    for c in d["claims"]:
        flag = " ⚠ agents disagreed" if c.get("agents_disagree") else ""
        L.append(f"### Claim {c['id']} — **{c['verdict']}** (confidence: {c['confidence']}){flag}")
        L.append("")
        if c.get("certainty"):
            L.append(f"*Certainty of evidence: **{c['certainty']['level']}** — {'; '.join(c['certainty']['reasons'])}.*")
            L.append("")
        for a in c["assessments"]:
            L.append(f"- *{a.get('agent', 'agent')}* → {a['verdict']}: {a.get('rationale', '').strip()}")
            if a.get("reproduction"):
                L.append(f"  - Reproduction: {a['reproduction']}" + (f" (worker `{a['worker_id']}`)" if a.get("worker_id") else ""))
            for e in a.get("evidence", []):
                L.append(f"  - {cite(pid, e)} “{e['quote']}”")
        if c.get("challenge"):
            L.append(f"- ⚖ skeptic review weakened this verdict (was {c['challenge']['before']}): {c['challenge'].get('issue') or ''}")
        if not c["assessments"]:
            L.append("- No agent produced an assessment for this claim.")
        for rc in c.get("related_checks", []):
            mark = "✔" if rc["status"] == "verified" else "✘"
            L.append(f"- {mark} automatic statistic check: {rc['detail']}" + "".join(f" {cite(pid, e)}" for e in rc["evidence"]))
        L.append("")
    L += ["## 4. Data and code check", ""]
    for k, title in (("verified", "Verified"), ("failed", "Failed"), ("not_run", "Could not be run / not assessed")):
        items = [x for x in d["data_code_checks"] if x.get("status") == k]
        L.append(f"**{title}**")
        L += [f"- {x['item']}: {x.get('detail', '')}" + "".join(f" {cite(pid, e)}" for e in x.get("evidence", []))
              + (f" (worker `{x['worker_id']}`)" if x.get("worker_id") else "") for x in items] or ["- none"]
        L.append("")
    L += ["## 5. Reporting gaps", "", "**Documented problems**"]
    probs = [p for p in d["problems"] if p.get("type") == "documented_problem"]
    L += [f"- {p['description']}" + "".join(f" {cite(pid, e)}" for e in p.get("evidence", [])) for p in probs] or ["- none found"]
    L += ["", "**Missing information**"]
    miss = [p for p in d["problems"] if p.get("type") != "documented_problem"]
    L += [f"- {p['description']}" + "".join(f" {cite(pid, e)}" for e in p.get("evidence", [])) for p in miss] or ["- none found"]
    L += ["", "## 6. Questions for the authors", ""]
    L += [f"{i}. {q}" for i, q in enumerate(d["questions"], 1)] or ["- none"]
    L += ["", "## 7. Recommendation", "", f"**{d['recommendation']}** — confidence: {d['confidence']}", "", d.get("recommendation_rationale", ""), ""]
    ap = d.get("appraisal") or {}
    if ap.get("items"):
        L += [f"## Appendix A. Methods appraisal — {ap['guideline']} ({ap.get('scope', '')})", "",
              "| Item | Status | Note | Source |", "|---|---|---|---|"]
        for it in ap["items"]:
            src = " ".join(cite(pid, e) for e in it.get("evidence", [])) or "—"
            L.append(f"| {it.get('item')} | {it.get('status')} | {(it.get('note') or '').replace('|', '/')} | {src} |")
        if ap.get("risk_of_bias"):
            L += ["", "**Risk of bias**", "", "| Domain | Judgement | Rationale |", "|---|---|---|"]
            L += [f"| {r.get('domain')} | {r.get('judgement')} | {(r.get('rationale') or '').replace('|', '/')} |" for r in ap["risk_of_bias"]]
        if ap.get("threats_to_validity"):
            L += ["", "**Threats to validity**", ""] + [f"- {t}" for t in ap["threats_to_validity"]]
        L.append("")
    if pv:
        L += ["## Appendix B. Provenance and limitations of this review", "",
              f"- Language model provider: **{pv.get('provider')}** (configured: {pv.get('configured')})"]
        L += [f"  - `{m}`: {v['calls']} calls, {v['tokens_in']} in / {v['tokens_out']} out tokens" for m, v in pv.get("models", {}).items()]
        L += [f"- Calls {pv.get('calls')} · cache hits {pv.get('cache_hits')} · retries {pv.get('retries')} · model fallbacks {pv.get('fallbacks')}",
              f"- Cost (estimate): ${pv.get('usd')} · wall time {pv.get('seconds')}s · {pv.get('date')} · {pv.get('software')}",
              f"- Citations machine-checked: {d['run']['citations']['checked']} (rejected: {d['run']['citations']['rejected']})"]
        if pv.get("estimate"):
            e = pv["estimate"]
            L.append(f"- Estimated pipeline cost: ${e['usd']} · {e['tokens_in']:,} in / {e['tokens_out']:,} out tokens · ~{e['minutes']} min — {e['basis']}")
        L += [f"- ⚠ {x}" for x in pv.get("limitations", [])]
        L.append("")
    L += ["---", f"<sub>Generated by VeriPaper (Daniel Valdez). Model: {d['run']['model']}. "
          f"Citations checked: {d['run']['citations']['checked']}, rejected: {d['run']['citations']['rejected']}. "
          f"Time: {d['run']['budget']['seconds']}s · Cost: ${d['run']['budget']['usd']}.</sub>", ""]
    return "\n".join(L)


def write(ctx, dossier):
    (ctx.run_dir / "dossier.json").write_text(json.dumps(dossier, indent=2, ensure_ascii=False))
    (ctx.run_dir / "dossier.md").write_text(render_md(dossier))


def readme_gaps(ctx):
    """Cheap, deterministic gap detection from the folder README."""
    txt = ctx.readme()
    out = []
    rules = [
        (r"controlled access|dbGaP|managed under", "Participant-level data are under controlled access and were not available for re-analysis."),
        (r"verification page|could not be downloaded|not available", "Some supplementary material listed by the authors could not be obtained."),
    ]
    for pat, msg in rules:
        m = re.search(pat, txt, re.I)
        if m:
            line_no = txt[: m.start()].count("\n") + 1
            line = txt.splitlines()[line_no - 1]
            out.append({"type": "missing_information", "description": msg, "agent": "readme_rules",
                        "evidence": [{"file": "README.md", "line_start": line_no, "line_end": line_no, "quote": line.strip()[:200]}]})
    if not any(f["kind"] == "code" for f in ctx.inventory["files"]):
        out.append({"type": "missing_information", "description": "No analysis code was supplied, so the computational pipeline could not be re-run.",
                    "agent": "inventory", "evidence": []})
    return out
