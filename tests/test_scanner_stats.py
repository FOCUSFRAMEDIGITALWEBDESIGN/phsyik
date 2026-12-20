"""Scanner statistics (RESEARCH_LOG 004) and core statistical helpers."""
import numpy as np
import pandas as pd

from quant_engine.analytics.stats import adjust_pvalues, wilson_ci
from quant_engine.analytics.timeseries import variance_ratio
from quant_engine.research.scanner import _cond_stats


def _frame(rows):
    return pd.DataFrame(rows, columns=["cond", "tday", "fwd_5"])


def test_pooled_mean_not_mean_of_daily_means():
    # day 1: one signal of +10; day 2: nine signals of 0  -> expected value per signal = 1.0
    rows = [("A", "2024-01-02", 10.0)] + [("A", "2024-01-03", 0.0)] * 9
    out = _cond_stats(_frame(rows), ["cond"], ["fwd_5"])
    r = out.loc[("A",)]
    assert abs(r["mean"] - 1.0) < 1e-12  # the buggy version gave 5.0
    assert r["n"] == 10 and r["n_days"] == 2
    assert abs(r["p_up"] - 0.1) < 1e-12


def test_cluster_se_wider_than_iid_for_clustered_signals():
    rng = np.random.default_rng(0)
    rows = []
    for d in range(60):
        day_effect = rng.normal(0, 1)
        for _ in range(20):  # 20 strongly correlated signals per day
            rows.append(("A", f"d{d}", day_effect + rng.normal(0, 0.1)))
    df = _frame(rows)
    out = _cond_stats(df, ["cond"], ["fwd_5"]).loc[("A",)]
    se_cluster = (out["ci_hi"] - out["ci_lo"]) / (2 * 1.96)
    se_iid = df["fwd_5"].std(ddof=1) / np.sqrt(len(df))
    assert se_cluster > 3 * se_iid


def test_bh_adjustment_monotone_and_bounded():
    p = np.array([0.001, 0.01, 0.02, 0.5, 0.9])
    adj = adjust_pvalues(p, "bh")
    assert np.all(adj >= p) and np.all(adj <= 1)
    order = np.argsort(p)
    assert np.all(np.diff(adj[order]) >= -1e-15)


def test_wilson_ci_contains_point_estimate():
    lo, hi = wilson_ci(55, 100)
    assert lo < 0.55 < hi


def test_variance_ratio_detects_autocorrelation():
    # RESEARCH_LOG 006: z must scale with sqrt(n)
    rng = np.random.default_rng(3)
    iid = rng.normal(size=20_000)
    ar = np.empty_like(iid)
    ar[0] = iid[0]
    for i in range(1, len(ar)):
        ar[i] = 0.2 * ar[i - 1] + iid[i]
    z_iid = variance_ratio(iid, 2)["z"]
    z_ar = variance_ratio(ar, 2)["z"]
    assert abs(z_iid) < 3
    assert z_ar > 8
