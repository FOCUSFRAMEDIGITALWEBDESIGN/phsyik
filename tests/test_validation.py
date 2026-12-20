import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

from quant_engine.analytics.stats import adjust_pvalues, wilson_ci
from quant_engine.backtest.metrics import max_drawdown, probabilistic_sharpe, sharpe, trade_stats
from quant_engine.backtest.validation import (HoldoutGuard, deflated_sharpe, holdout_boundary, pbo_cscv,
                                              purged_kfold, walk_forward_windows)


@pytest.mark.parametrize("method,sm", [("bonferroni", "bonferroni"), ("holm", "holm"), ("bh", "fdr_bh"),
                                       ("by", "fdr_by")])
def test_adjust_pvalues_matches_statsmodels(method, sm):
    p = np.random.default_rng(0).uniform(0, 0.2, 50)
    ours = adjust_pvalues(p, method)
    ref = multipletests(p, method=sm)[1]
    assert np.allclose(ours, ref)


def test_pbo_noise_vs_signal():
    rng = np.random.default_rng(3)
    noise = rng.normal(0, 0.01, (2000, 30))
    pbo_noise = pbo_cscv(noise, S=10)["pbo"]
    assert 0.25 < pbo_noise < 0.75  # pure noise: IS winner is a coin flip OOS
    sig = noise.copy()
    sig[:, 0] += 0.004  # one genuinely better strategy
    assert pbo_cscv(sig, S=10)["pbo"] < 0.1


def test_dsr_penalises_many_trials():
    rng = np.random.default_rng(5)
    r = rng.normal(0.0005, 0.01, 1500)
    d1 = deflated_sharpe(r, n_trials=1)["dsr"]
    d100 = deflated_sharpe(r, n_trials=100, var_sr=(1 / 1500))["dsr"]
    assert d100 < d1


def test_psr_and_sharpe_basic():
    r = pd.Series([0.01, -0.005, 0.007, 0.002, -0.001] * 60)
    assert sharpe(r) > 0
    assert probabilistic_sharpe(r) > 0.95
    assert max_drawdown(pd.Series([0.1, -0.5, 0.2])) == pytest.approx(-0.5)


def test_trade_stats_profit_factor():
    t = pd.DataFrame({"pnl": [10, -5, 20, -5], "ret_notional": [0.01, -0.005, 0.02, -0.005],
                      "commission": [0, 0, 0, 0], "bars_held": [1, 1, 1, 1], "side": [1, -1, 1, 1]})
    s = trade_stats(t)
    assert s["profit_factor"] == pytest.approx(3.0)
    assert s["win_rate"] == pytest.approx(0.5)
    assert s["expected_value"] == pytest.approx(0.5 * 0.015 - 0.5 * 0.005)


def test_holdout_boundary_and_guard(tmp_path):
    days = pd.bdate_range("2020-01-01", periods=100)
    b = holdout_boundary(days, 0.2)
    assert b == days[80]
    g = HoldoutGuard(tmp_path / "reg.json")
    assert g.unlock("s", "X", {"a": 1})
    assert g.unlock("s", "X", {"a": 1})          # same frozen config: allowed (re-run)
    assert not g.unlock("s", "X", {"a": 2})      # different config: refused
    assert g.unlock("s", "X", {"a": 2}, force=True)
    assert g.reg["s|X"]["contaminated"]


def test_walk_forward_windows_are_disjoint_and_ordered():
    days = pd.bdate_range("2010-01-01", periods=2000)
    w = walk_forward_windows(days, 500, 250)
    for a, b in zip(w, w[1:]):
        assert a.test_end <= b.test_start
    for x in w:
        assert x.train_end <= x.test_start


def test_purged_kfold_has_no_overlap():
    t0 = pd.Series(pd.date_range("2020-01-01", periods=200, freq="h"))
    t1 = t0 + pd.Timedelta(hours=5)
    for tr, te in purged_kfold(t0, t1, n_splits=5, embargo_frac=0.02):
        a, b = t0.iloc[te].min(), t1.iloc[te].max()
        overl = (t1.iloc[tr] >= a) & (t0.iloc[tr] <= b)
        assert not overl.any()


def test_wilson_ci_contains_p():
    lo, hi = wilson_ci(48, 100)
    assert lo < 0.48 < hi
