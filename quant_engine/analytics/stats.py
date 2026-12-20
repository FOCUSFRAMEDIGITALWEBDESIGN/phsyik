"""Statistical inference utilities: hypothesis tests, confidence intervals,
multiple-testing corrections, bootstrap."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats


# ------------------------------------------------------------------ proportions
def wilson_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    z = stats.norm.ppf(1 - alpha / 2)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (centre - half, centre + half)


def binom_test_p(k: int, n: int, p0: float = 0.5) -> float:
    if n == 0:
        return 1.0
    return float(stats.binomtest(k, n, p0).pvalue)


# ------------------------------------------------------------------ means
def mean_ci(x, alpha: float = 0.05) -> tuple[float, float, float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 2:
        return (float("nan"),) * 3
    m = x.mean()
    se = x.std(ddof=1) / math.sqrt(n)
    t = stats.t.ppf(1 - alpha / 2, n - 1)
    return float(m), float(m - t * se), float(m + t * se)


def ttest_mean(x, mu0: float = 0.0) -> tuple[float, float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 3 or x.std(ddof=1) == 0:
        return 0.0, 1.0
    res = stats.ttest_1samp(x, mu0)
    return float(res.statistic), float(res.pvalue)


def hac_tstat(x, lags: int | None = None) -> tuple[float, float]:
    """Newey-West HAC t-statistic and two-sided p-value for mean(x) = 0.
    Needed when observations overlap (e.g. multi-bar forward returns)."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10:
        return 0.0, 1.0
    if lags is None:
        lags = int(4 * (n / 100) ** (2 / 9))
    e = x - x.mean()
    s = e @ e / n
    for L in range(1, min(lags, n - 1) + 1):
        w = 1 - L / (lags + 1)
        s += 2 * w * (e[L:] @ e[:-L]) / n
    se = math.sqrt(max(s, 1e-300) / n)
    t = x.mean() / se
    return float(t), float(2 * stats.norm.sf(abs(t)))


# ------------------------------------------------------------------ multiple testing
def adjust_pvalues(p, method: str = "bh") -> np.ndarray:
    """Multiple-testing correction. methods: bonferroni, holm, bh (Benjamini-Hochberg FDR),
    by (Benjamini-Yekutieli FDR under arbitrary dependence)."""
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ps = p[order]
    if method == "bonferroni":
        adj = np.minimum(1, ps * n)
    elif method == "holm":
        adj = np.minimum(1, np.maximum.accumulate(ps * (n - np.arange(n))))
    elif method in ("bh", "by"):
        c = 1.0 if method == "bh" else np.sum(1.0 / np.arange(1, n + 1))
        raw = ps * n * c / np.arange(1, n + 1)
        adj = np.minimum(1, np.minimum.accumulate(raw[::-1])[::-1])
    else:
        raise ValueError(method)
    out = np.empty(n)
    out[order] = adj
    return out


# ------------------------------------------------------------------ bootstrap
def stationary_bootstrap_indices(n: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """Politis & Romano (1994) stationary bootstrap index sequence."""
    idx = np.empty(n, dtype=np.int64)
    p = 1.0 / mean_block
    idx[0] = rng.integers(n)
    jumps = rng.random(n) < p
    starts = rng.integers(0, n, size=n)
    for t in range(1, n):
        idx[t] = starts[t] if jumps[t] else (idx[t - 1] + 1) % n
    return idx


def bootstrap_stat(x, func, n_boot: int = 2000, block: float | None = None, seed: int = 0,
                   alpha: float = 0.05) -> dict:
    """Bootstrap distribution of func(x). Uses the stationary bootstrap if ``block`` is
    given (serially dependent data), otherwise iid resampling."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    rng = np.random.default_rng(seed)
    n = len(x)
    if n < 5:
        return {"estimate": float("nan"), "lo": float("nan"), "hi": float("nan"), "p_le_0": float("nan")}
    vals = np.empty(n_boot)
    for b in range(n_boot):
        ii = stationary_bootstrap_indices(n, block, rng) if block else rng.integers(0, n, n)
        vals[b] = func(x[ii])
    return {"estimate": float(func(x)), "lo": float(np.quantile(vals, alpha / 2)),
            "hi": float(np.quantile(vals, 1 - alpha / 2)), "p_le_0": float(np.mean(vals <= 0)),
            "dist": vals}


def ann_sharpe(x, periods: int = 252) -> float:
    s = np.std(x, ddof=1)
    return float(np.mean(x) / s * math.sqrt(periods)) if s > 0 else 0.0


# ------------------------------------------------------------------ distribution tests
def normality(x) -> dict:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    jb = stats.jarque_bera(x)
    return {"skew": float(stats.skew(x)), "excess_kurtosis": float(stats.kurtosis(x)),
            "jb_stat": float(jb.statistic), "jb_p": float(jb.pvalue)}


def two_sample(x, y) -> dict:
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    t = stats.ttest_ind(x, y, equal_var=False)
    mw = stats.mannwhitneyu(x, y, alternative="two-sided")
    ks = stats.ks_2samp(x, y)
    return {"welch_t": float(t.statistic), "welch_p": float(t.pvalue), "mw_p": float(mw.pvalue),
            "ks_p": float(ks.pvalue)}


def describe_returns(x) -> dict:
    x = pd.Series(x).dropna()
    if len(x) == 0:
        return {}
    m, lo, hi = mean_ci(x)
    t, p = ttest_mean(x)
    k = int((x > 0).sum())
    n = int((x != 0).sum())
    wlo, whi = wilson_ci(k, n)
    return {"n": int(len(x)), "mean": m, "mean_ci_lo": lo, "mean_ci_hi": hi, "median": float(x.median()),
            "std": float(x.std(ddof=1)), "p_up": k / n if n else float("nan"), "p_up_ci": (wlo, whi),
            "t": t, "p": p}
