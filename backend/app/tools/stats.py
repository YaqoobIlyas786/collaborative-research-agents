"""A tiny, dependency-free statistics engine for Agent 4.

Implements a paired t-test with a real two-sided p-value (via the regularized
incomplete beta function), Cohen's d, and a confidence interval — all in the
standard library, so the project stays lightweight. These computations are the
"stats engine" tool the Data Analysis agent calls.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import mean, stdev
from typing import List, Tuple


def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, EPS, FPMIN = 200, 3e-16, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_two_sided_p(t: float, df: float) -> float:
    """Two-sided p-value for a t statistic with `df` degrees of freedom."""
    if df <= 0:
        return float("nan")
    x = df / (df + t * t)
    return _betai(0.5 * df, 0.5, x)


@dataclass
class TTestResult:
    n: int
    mean_diff: float
    sd_diff: float
    t: float
    df: int
    p: float
    cohens_d: float
    ci95: Tuple[float, float]


def paired_ttest(a: List[float], b: List[float]) -> TTestResult:
    """Paired t-test of (a - b). `a` = proposed, `b` = baseline."""
    diffs = [ai - bi for ai, bi in zip(a, b)]
    n = len(diffs)
    md = mean(diffs)
    sd = stdev(diffs) if n > 1 else 0.0
    se = sd / math.sqrt(n) if n > 0 and sd > 0 else 1e-9
    t = md / se
    df = n - 1
    p = t_two_sided_p(t, df)
    d = md / sd if sd > 0 else 0.0
    # ~95% CI using a t critical value (normal approx for the critical value).
    tcrit = 2.262 if n <= 10 else 1.96  # t_0.975 for df≈9; good enough for the demo
    ci = (md - tcrit * se, md + tcrit * se)
    return TTestResult(n, md, sd, t, df, p, d, ci)
