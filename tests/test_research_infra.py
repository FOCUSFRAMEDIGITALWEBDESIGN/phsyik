"""Monte Carlo, PBO robustness, holdout registry locking and data-quality filters."""
import json

import numpy as np
import pandas as pd

from quant_engine.backtest.robustness import mc_trade_resample
from quant_engine.backtest.validation import HoldoutGuard, _invalidate, pbo_cscv
from quant_engine.data.quality import KNOWN_BAD_PERIODS, drop_bad_periods


def test_mc_constant_returns_exact():
    r = np.full(50, 0.001)
    out = mc_trade_resample(r, n_sims=200)
    assert out["n_sims"] == 200
    assert abs(out["final_quantiles"]["0.5"] - 1.001 ** 50) < 1e-12
    assert out["maxdd_quantiles"]["0.01"] == 0.0
    assert out["p_loss"] == 0.0 and out["risk_of_ruin"] == 0.0


def test_mc_chunked_matches_expectation_and_bounded_shapes():
    # many trades -> forces several chunks (2e7 / 300000 = 66 sims per chunk)
    rng = np.random.default_rng(1)
    r = rng.normal(0.0, 0.001, 300_000)
    out = mc_trade_resample(r, n_sims=150)
    paths = np.asarray(out["sample_paths"])
    assert paths.shape[0] == 50 and paths.shape[1] > 100
    # log final equity ~ N(n*mean(log1p r), n*var): median close to exp(sum log1p(r))
    expected = np.exp(np.log1p(r).sum())
    assert 0.5 * expected < out["final_quantiles"]["0.5"] < 2.0 * expected


def test_mc_small_chunks_collect_50_paths():
    rng = np.random.default_rng(2)
    r = rng.normal(0.0, 0.001, 1_000_000)  # chunk = 20 sims
    out = mc_trade_resample(r, n_sims=60)
    assert np.asarray(out["sample_paths"]).shape[0] == 50


def test_pbo_handles_configs_without_trades():
    rng = np.random.default_rng(0)
    M = rng.normal(0, 0.01, (800, 8))
    M[:, 3] = 0.0  # never trades -> -inf metric
    res = pbo_cscv(M, S=16)
    assert 0.0 <= res["pbo"] <= 1.0
    assert np.isfinite(res["perf_degradation_slope"])


def test_holdout_guard_parallel_writers_do_not_lose_records(tmp_path):
    p = tmp_path / "reg.json"
    g1, g2 = HoldoutGuard(p), HoldoutGuard(p)  # both hold a stale (empty) view
    assert g1.unlock("a", "X", {"p": 1})
    assert g2.unlock("b", "X", {"p": 2})
    assert not g2.unlock("a", "X", {"p": 9})  # different config refused
    assert g2.unlock("a", "X", {"p": 1})  # same config allowed
    reg = json.loads(p.read_text())
    assert set(reg) == {"a|X", "b|X"}
    assert len(reg["a|X"]["accesses"]) == 2


def test_invalidate_archives_and_flags(tmp_path):
    p = tmp_path / "reg.json"
    g = HoldoutGuard(p)
    g.unlock("s1", "DAX40", {"p": 1})
    g.unlock("s1", "SPX500", {"p": 1})
    with g._locked():
        keys = _invalidate(g, "DAX40", "bad data", "overlap")
    assert keys == ["s1|DAX40"]
    reg = json.loads(p.read_text())
    assert reg["s1|DAX40"]["contaminated"] is True and reg["s1|DAX40"]["config_hash"] is None
    assert reg["_archived"][0]["record"]["config"] == {"p": 1}
    assert reg["s1|SPX500"]["contaminated"] is False
    # a new evaluation is allowed once, and stays flagged as contaminated
    g2 = HoldoutGuard(p)
    assert g2.unlock("s1", "DAX40", {"p": 2})
    assert json.loads(p.read_text())["s1|DAX40"]["contaminated"] is True


def test_drop_bad_periods_dax():
    period = KNOWN_BAD_PERIODS["DAX40"][0]
    ts = pd.to_datetime(["2020-06-12 15:00", period["start"], "2022-01-03 09:00", period["end"], "2024-01-02 09:00"],
                        utc=True)
    df = pd.DataFrame({"ts": ts, "close": [12000.0, 3100.0, 4300.0, 16500.0, 16700.0]})
    out = drop_bad_periods(df, "DAX40")
    assert out["close"].tolist() == [12000.0, 16500.0, 16700.0]
    # other instruments untouched
    assert len(drop_bad_periods(df, "SPX500")) == len(df)
