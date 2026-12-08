# VeriPaper — veristats
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Pure-python statistics for re-checking papers. No numpy/scipy needed, so it
# runs anywhere — including inside worker sandboxes where agents import it:
#
#     from veristats import *
#     p_from_z(2.44)            -> 0.0147
#     two_prop_test(41, 605, 45, 267)
#
# Accuracy is ~1e-10 for the distribution functions, which is plenty for
# checking values reported with 2-4 significant digits.

import math

__all__ = [
    "norm_cdf", "norm_sf", "norm_ppf", "t_sf", "chi2_sf", "f_sf",
    "p_from_z", "p_from_t", "p_from_chi2", "p_from_f", "p_from_r",
    "z_from_p", "two_prop_test", "chi2_contingency", "fisher_exact",
    "wilson_ci", "odds_ratio", "relative_risk", "diff_z", "auc_se_hanley",
    "compare_auc_independent", "grim", "ci_symmetry_log", "se_from_ci",
    "p_from_ci", "allele_freq_test", "round_interval", "rounds_to",
]


# ---------------------------------------------------------------- normal
def norm_cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2))


def norm_sf(x):
    return 0.5 * math.erfc(x / math.sqrt(2))


def norm_ppf(p):
    """Inverse normal (Acklam's algorithm + one Newton step)."""
    if not 0 < p < 1:
        raise ValueError("p must be in (0,1)")
    a = [-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02, 1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02, 6.680131188771972e01, -1.328068155288572e01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00, -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00]
    lo = 0.02425
    if p < lo:
        q = math.sqrt(-2 * math.log(p))
        x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    elif p > 1 - lo:
        q = math.sqrt(-2 * math.log(1 - p))
        x = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    else:
        q = p - 0.5
        r = q * q
        x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    e = norm_cdf(x) - p
    return x - e * math.sqrt(2 * math.pi) * math.exp(x * x / 2)


# ------------------------------------------------- incomplete beta / gamma
def _betacf(a, b, x):
    # continued fraction (Numerical Recipes, modified Lentz)
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1) < 3e-14:
            break
    return h


def betainc(a, b, x):
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1 - math.exp(lbt) * _betacf(b, a, 1 - x) / b


def gammaincc(a, x):
    """Regularized upper incomplete gamma Q(a, x)."""
    if x <= 0:
        return 1.0
    if x < a + 1:
        # series for P, then 1-P
        s = term = 1.0 / a
        n = a
        for _ in range(1000):
            n += 1
            term *= x / n
            s += term
            if abs(term) < abs(s) * 1e-15:
                break
        return 1 - s * math.exp(-x + a * math.log(x) - math.lgamma(a))
    # continued fraction for Q
    tiny = 1e-300
    b = x + 1 - a
    c, d = 1 / tiny, 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = d if abs(d) > tiny else tiny
        c = b + an / c
        c = c if abs(c) > tiny else tiny
        d = 1 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def t_sf(t, df):
    x = df / (df + t * t)
    p = 0.5 * betainc(df / 2, 0.5, x)
    return p if t >= 0 else 1 - p


def chi2_sf(x, df):
    return gammaincc(df / 2, x / 2)


def f_sf(f, d1, d2):
    return betainc(d2 / 2, d1 / 2, d2 / (d2 + d1 * f)) if f > 0 else 1.0


# --------------------------------------------------------------- p-values
def p_from_z(z, tails=2):
    return min(1.0, tails * norm_sf(abs(z)))


def p_from_t(t, df, tails=2):
    return min(1.0, tails * t_sf(abs(t), df))


def p_from_chi2(x, df):
    return chi2_sf(x, df)


def p_from_f(f, d1, d2):
    return f_sf(f, d1, d2)


def p_from_r(r, n, tails=2):
    df = n - 2
    if abs(r) >= 1:
        return 0.0
    return p_from_t(r * math.sqrt(df / (1 - r * r)), df, tails)


def z_from_p(p, tails=2):
    return norm_ppf(1 - p / tails)


# ------------------------------------------------------------ proportions
def wilson_ci(k, n, conf=0.95):
    z = norm_ppf(1 - (1 - conf) / 2)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return mid - half, mid + half


def two_prop_test(k1, n1, k2, n2):
    """Pooled two-proportion z test."""
    p1, p2 = k1 / n1, k2 / n2
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se else float("inf")
    return {"p1": p1, "p2": p2, "diff": p1 - p2, "z": z, "p": p_from_z(z)}


def allele_freq_test(f1, n1, f2, n2):
    """Compare allele frequencies given as fractions of n chromosomes."""
    return two_prop_test(round(f1 * n1), n1, round(f2 * n2), n2)


def chi2_contingency(table, correction=True):
    rows, cols = len(table), len(table[0])
    rt = [sum(r) for r in table]
    ct = [sum(table[i][j] for i in range(rows)) for j in range(cols)]
    n = sum(rt)
    x = 0.0
    yates = correction and rows == 2 and cols == 2
    for i in range(rows):
        for j in range(cols):
            e = rt[i] * ct[j] / n
            d = abs(table[i][j] - e)
            if yates:
                d = max(0.0, d - 0.5)
            x += d * d / e if e else 0
    df = (rows - 1) * (cols - 1)
    return {"chi2": x, "df": df, "p": chi2_sf(x, df)}


def fisher_exact(a, b, c, d):
    """Two-sided Fisher exact test for [[a,b],[c,d]]."""
    r1, r2, c1 = a + b, c + d, a + c
    n = r1 + r2

    def lp(x):
        return (math.lgamma(r1 + 1) + math.lgamma(r2 + 1) + math.lgamma(c1 + 1) + math.lgamma(n - c1 + 1)
                - math.lgamma(n + 1) - math.lgamma(x + 1) - math.lgamma(r1 - x + 1) - math.lgamma(c1 - x + 1) - math.lgamma(r2 - c1 + x + 1))

    lo, hi = max(0, c1 - r2), min(r1, c1)
    obs = lp(a)
    p = sum(math.exp(lp(x)) for x in range(lo, hi + 1) if lp(x) <= obs + 1e-7)
    return {"odds_ratio": (a * d) / (b * c) if b * c else float("inf"), "p": min(1.0, p)}


def odds_ratio(a, b, c, d, conf=0.95):
    """OR with Woolf CI. Adds 0.5 to every cell if any is zero."""
    if 0 in (a, b, c, d):
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    orr = a * d / (b * c)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    z = norm_ppf(1 - (1 - conf) / 2)
    return {"or": orr, "lo": math.exp(math.log(orr) - z * se), "hi": math.exp(math.log(orr) + z * se), "se_log": se}


def relative_risk(k1, n1, k2, n2, conf=0.95):
    rr = (k1 / n1) / (k2 / n2)
    se = math.sqrt(1 / k1 - 1 / n1 + 1 / k2 - 1 / n2)
    z = norm_ppf(1 - (1 - conf) / 2)
    return {"rr": rr, "lo": math.exp(math.log(rr) - z * se), "hi": math.exp(math.log(rr) + z * se)}


# ----------------------------------------------------- estimates & CIs
def diff_z(m1, se1, m2, se2):
    """z for the difference of two independent estimates given as m ± se."""
    z = (m1 - m2) / math.sqrt(se1 * se1 + se2 * se2)
    return {"z": z, "p": p_from_z(z)}


def se_from_ci(lo, hi, conf=0.95, log=False):
    z = norm_ppf(1 - (1 - conf) / 2)
    if log:
        return (math.log(hi) - math.log(lo)) / (2 * z)
    return (hi - lo) / (2 * z)


def p_from_ci(est, lo, hi, null=None, ratio=False, conf=0.95):
    """Approximate p from an estimate and its CI (Altman & Bland 2011)."""
    if ratio:
        se = se_from_ci(lo, hi, conf, log=True)
        z = math.log(est) / se
    else:
        se = se_from_ci(lo, hi, conf)
        z = (est - (null or 0)) / se
    return {"z": z, "p": p_from_z(z), "se": se}


def ci_symmetry_log(est, lo, hi):
    """Ratio CIs should be symmetric on the log scale; returns the asymmetry.
    > ~0.05 usually means a typo or a different method than stated."""
    a, b = math.log(est) - math.log(lo), math.log(hi) - math.log(est)
    return abs(a - b) / max(a, b) if max(a, b) > 0 else 0.0


def auc_se_hanley(auc, n_pos, n_neg):
    q1 = auc / (2 - auc)
    q2 = 2 * auc * auc / (1 + auc)
    return math.sqrt((auc * (1 - auc) + (n_pos - 1) * (q1 - auc * auc) + (n_neg - 1) * (q2 - auc * auc)) / (n_pos * n_neg))


def compare_auc_independent(auc1, auc2, n_pos, n_neg):
    """Upper bound check only: real comparisons of nested models on the same
    people need DeLong with correlation, which requires raw predictions."""
    s1, s2 = auc_se_hanley(auc1, n_pos, n_neg), auc_se_hanley(auc2, n_pos, n_neg)
    return diff_z(auc2, s2, auc1, s1)


# ----------------------------------------------------- consistency tests
def grim(mean, n, decimals=2, items=1):
    """GRIM test: can a mean of n integer scores round to this value?"""
    target = round(mean, decimals)
    total = mean * n * items
    for s in (math.floor(total), math.ceil(total)):
        if round(s / (n * items), decimals) == target:
            return True
    return False


def round_interval(value_str):
    """'0.014' -> (0.0135, 0.0145): every true value that would print like this."""
    s = value_str.strip()
    dec = len(s.split(".")[1]) if "." in s else 0
    v = float(s)
    h = 0.5 * 10 ** (-dec)
    return v - h, v + h


def rounds_to(x, value_str):
    lo, hi = round_interval(value_str)
    return lo <= x <= hi
