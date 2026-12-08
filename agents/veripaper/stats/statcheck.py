# VeriPaper — automatic statistics check
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Finds reported test results in the paper text (t, F, chi2, Z, r, ratios with
# CIs, "a ± se vs b ± se (Z = ..)") and recomputes them. No LLM involved, so
# it's free, instant and deterministic. Each result keeps the verbatim match
# and its page, which is what ends up cited in the dossier.
#
# Rounding is handled the statcheck way: a reported p is consistent if ANY
# value of the test statistic that prints the same could produce a p that
# prints the same.

import math
import re

from . import veristats as vs

P = r"[Pp]\s*(?:value)?\s*([<=>≤≥])\s*(\d*\.\d+|\d+(?:\.\d+)?\s*[x×]\s*10\s*[-−–]\s*\d+)"
NUM = r"-?\d*\.?\d+"
SEP = r"\s*[,;:]?\s*"

PATTERNS = {
    "z": re.compile(rf"\b[Zz]\s*=\s*({NUM}){SEP}\(?{P}"),
    "t": re.compile(rf"\bt\s*\(\s*(\d+(?:\.\d+)?)\s*\)\s*=\s*({NUM}){SEP}{P}"),
    "f": re.compile(rf"\bF\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*=\s*({NUM}){SEP}{P}"),
    "chi2": re.compile(rf"(?:χ2|χ²|χ\s2|chi-?squared?|X2)\s*(?:\(\s*(?:df\s*=\s*)?(\d+)[^)]{{0,12}}\))?\s*=\s*({NUM}){SEP}(?:df\s*=\s*(\d+){SEP})?{P}", re.I),
    "r": re.compile(rf"\br\s*\(\s*(\d+)\s*\)\s*=\s*(-?0?\.\d+){SEP}{P}"),
}
RATIO = re.compile(
    r"\b(odds ratio|hazard ratio|relative risk|risk ratio|OR|HR|RR)\b[^0-9]{0,30}?(\d+\.\d+)\s*[(\[;,]\s*(?:95\s*%\s*(?:CI|confidence interval)?\s*[,:=]?\s*)?(\d+\.\d+)\s*(?:to|–|—|-|,)\s*(\d+\.\d+)",
    re.I,
)
PM = re.compile(r"(\d*\.\d+)\s*(?:±|\+/-|\+-| t )\s*(\d*\.\d+)")
ZONLY = re.compile(rf"\b[Zz]\s*=\s*({NUM})")


def _p_value(s):
    s = s.replace("−", "-").replace("–", "-").replace("×", "x")
    m = re.match(r"(\d+(?:\.\d+)?)\s*x\s*10\s*-\s*(\d+)", s)
    return float(m.group(1)) * 10 ** -int(m.group(2)) if m else float(s)


def _p_range(fn, stat_str):
    """p over the rounding interval of the reported statistic."""
    lo, hi = vs.round_interval(stat_str.lstrip("-"))
    ps = [fn(max(lo, 1e-12)), fn(hi)]
    return min(ps), max(ps)


def _consistent(op, p_rep_str, pmin, pmax):
    p_rep = _p_value(p_rep_str)
    if op in "<≤":
        return pmin < p_rep + 1e-12
    if op in ">≥":
        return pmax > p_rep - 1e-12
    if "x" in p_rep_str or "×" in p_rep_str:
        return pmin <= p_rep * 1.5 and pmax >= p_rep / 1.5
    lo, hi = vs.round_interval(p_rep_str)
    return pmax >= lo and pmin <= hi


def _decision_error(op, p_rep_str, pmin, pmax, alpha=0.05):
    p_rep = _p_value(p_rep_str)
    rep_sig = p_rep < alpha or (op in "<≤" and p_rep <= alpha)
    return rep_sig != (pmax < alpha) and rep_sig != (pmin < alpha)


def scan_text(text):
    """Returns a list of checks found in one page of text."""
    flat = re.sub(r"\s+", " ", text)
    out = []
    for kind, rx in PATTERNS.items():
        for m in rx.finditer(flat):
            g = m.groups()
            try:
                if kind == "z":
                    stat, op, p = g[0], g[1], g[2]
                    fn, label = (lambda x: vs.p_from_z(x)), f"Z = {stat}"
                elif kind == "t":
                    df, stat, op, p = float(g[0]), g[1], g[2], g[3]
                    fn, label = (lambda x, df=df: vs.p_from_t(x, df)), f"t({g[0]}) = {stat}"
                elif kind == "f":
                    d1, d2, stat, op, p = int(g[0]), int(g[1]), g[2], g[3], g[4]
                    fn, label = (lambda x, a=d1, b=d2: vs.p_from_f(x, a, b)), f"F({d1},{d2}) = {stat}"
                elif kind == "chi2":
                    df = g[0] or g[2]
                    if not df:
                        continue  # no df, can't recompute
                    stat, op, p = g[1], g[3], g[4]
                    fn, label = (lambda x, d=int(df): vs.p_from_chi2(x, d)), f"χ²({df}) = {stat}"
                else:
                    df, stat, op, p = int(g[0]), g[1], g[2], g[3]
                    fn, label = (lambda x, n=df + 2: vs.p_from_r(x, n)), f"r({df}) = {stat}"
                pmin, pmax = _p_range(fn, stat)
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            ok = _consistent(op, p, pmin, pmax)
            out.append({
                "test": kind, "quote": m.group(0).strip(), "reported": f"{label}, P {op} {p}",
                "recomputed_p": [pmin, pmax], "consistent": ok,
                "decision_error": (not ok) and _decision_error(op, p, pmin, pmax),
            })

    for m in RATIO.finditer(flat):
        try:
            est, lo, hi = float(m.group(2)), float(m.group(3)), float(m.group(4))
        except ValueError:
            continue
        if not (0 < lo <= est <= hi):
            out.append({"test": "ratio_ci", "quote": m.group(0).strip(), "reported": f"{m.group(1)} {est} ({lo}–{hi})",
                        "consistent": False, "detail": "point estimate lies outside its own confidence interval"})
            continue
        asym = vs.ci_symmetry_log(est, lo, hi)
        # rounding alone can create asymmetry when the numbers are small
        tol = 0.12 if min(lo, est) >= 0.5 else 0.25
        out.append({"test": "ratio_ci", "quote": m.group(0).strip(), "reported": f"{m.group(1)} {est} ({lo}–{hi})",
                    "consistent": asym <= tol, "asymmetry": round(asym, 3),
                    "detail": f"CI asymmetry on log scale = {asym:.3f}" + ("" if asym <= tol else " — CI is not symmetric around the estimate (typo or unstated method)")})

    # "0.50 ± 0.06 ... 0.16 ± 0.03 (Z = 2.44, P = 0.014)" style comparisons
    for sent in re.split(r"(?<=[.;])\s+(?=[A-Z(])", flat):
        pms = PM.findall(sent)
        zm = ZONLY.search(sent)
        if len(pms) == 2 and zm:
            (m1, s1), (m2, s2) = [(float(a), float(b)) for a, b in pms]
            if s1 <= 0 or s2 <= 0:
                continue
            z_rep = float(zm.group(1))
            r = vs.diff_z(m1, s1, m2, s2)
            # allow for rounding of the four inputs
            close = abs(abs(r["z"]) - abs(z_rep)) <= max(0.35, 0.15 * abs(z_rep))
            out.append({"test": "diff_z", "quote": sent.strip()[:300], "reported": f"{m1} ± {s1} vs {m2} ± {s2}, Z = {z_rep}",
                        "recomputed_z": round(r["z"], 2), "consistent": close,
                        "detail": (f"(m1-m2)/sqrt(se1²+se2²) = {r['z']:.2f}" + ("" if close else
                                   f" but the paper reports Z = {z_rep}; the ± values may be SDs not SEs, or a different test was used"))})
    return out


def run(ctx):
    """Scan every pdf page of the paper; returns check items for the dossier."""
    items = []
    for f in ctx.inventory["files"]:
        if f["kind"] not in ("paper", "supplement"):
            continue
        for page in range(1, (f.get("pages") or 0) + 1):
            text = ctx.page_text(f["path"], page) or ""
            for r in scan_text(text):
                if r["test"] in ("z", "t", "f", "chi2", "r"):
                    lo, hi = r["recomputed_p"]
                    detail = f"Reported {r['reported']}; recomputed P ∈ [{lo:.3g}, {hi:.3g}]"
                    if not r["consistent"]:
                        detail += " — INCONSISTENT" + (" and changes significance at 0.05" if r.get("decision_error") else "")
                else:
                    detail = f"Reported {r['reported']}. {r.get('detail', '')}"
                items.append({
                    "item": f"Statistic check ({r['test']}) p.{page}",
                    "status": "verified" if r["consistent"] else "failed",
                    "detail": detail.strip(),
                    "evidence": [{"file": f["path"], "page": page, "quote": _quote(text, r["quote"])}],
                    "agent": "statcheck",
                    "raw": r,
                })
    return items


def _quote(page_text, match):
    """The match was made on whitespace-flattened text; the verifier normalizes
    whitespace too, so the flat form is fine as a quote. Keep it short."""
    return match[:240]
