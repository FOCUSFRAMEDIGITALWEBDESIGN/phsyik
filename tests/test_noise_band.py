import numpy as np
import pandas as pd
import pytest

from quant_engine.strategies.noise_band import NoiseBand


def _multi_day(n_days=25, n_min=60, seed=0):
    rng = np.random.default_rng(seed)
    frames = []
    price = 100.0
    for d in pd.bdate_range("2024-01-02", periods=n_days):
        idx = pd.date_range(d.tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30),
                            periods=n_min, freq="1min").tz_convert("UTC")
        steps = rng.normal(0, 0.001, n_min)
        c = price * np.exp(np.cumsum(steps))
        o = np.r_[price * (1 + rng.normal(0, 0.002)), c[:-1]]
        price = c[-1]
        df = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                           "volume": np.nan}, index=idx)
        loc = idx.tz_convert("America/New_York")
        df["local"] = loc
        df["minute_of_day"] = loc.hour * 60 + loc.minute
        df["tday"] = d
        frames.append(df)
    return pd.concat(frames)


def test_sigma_matches_definition():
    bars = _multi_day()
    nb = NoiseBand(lookback_days=14, k=1.0, grid_min=30)
    nb.prepare(bars)
    days = pd.DatetimeIndex(bars["tday"]).unique()
    d = days[20]
    j = 30  # bar ending 30 minutes after the open (start minute 9:59)
    moves = []
    for p in days[6:20]:
        x = bars[bars["tday"] == p]
        moves.append(abs(x["close"].iloc[j - 1] / x["open"].iloc[0] - 1))
    sig = np.mean(moves)
    x = bars[bars["tday"] == d]
    o = x["open"].iloc[0]
    pc = bars[bars["tday"] == days[19]]["close"].iloc[-1]
    i = bars.index.get_loc(x.index[j - 1])
    assert nb.ub[i] == pytest.approx(max(o, pc) * (1 + sig))
    assert nb.lb[i] == pytest.approx(min(o, pc) * (1 - sig))


def test_no_lookahead_in_bands():
    bars = _multi_day(n_days=30)
    full = NoiseBand()
    full.prepare(bars)
    cut_day = pd.DatetimeIndex(bars["tday"]).unique()[22]
    part = bars[bars["tday"] <= cut_day]
    trunc = NoiseBand()
    trunc.prepare(part)
    n = len(part)
    a, b = full.ub[:n], trunc.ub[:n]
    m = np.isfinite(a)
    assert np.allclose(a[m], b[m])
    assert np.allclose(full.lev[:n], trunc.lev[:n])
    # perturb the last day: earlier decisions must be unchanged
    pert = part.copy()
    last = pert["tday"] == cut_day
    pert.loc[last, ["open", "high", "low", "close"]] *= 1.05
    p2 = NoiseBand()
    p2.prepare(pert)
    first_last = np.flatnonzero(last.to_numpy())[0]
    assert np.allclose(np.nan_to_num(trunc.ub[:first_last]), np.nan_to_num(p2.ub[:first_last]))


def test_decision_grid_every_30_minutes():
    bars = _multi_day(n_days=20, n_min=390)
    nb = NoiseBand(grid_min=30)
    nb.prepare(bars)
    m = nb.decision_mask()
    ends = bars["minute_of_day"].to_numpy()[m] + 1
    assert set(np.unique(ends % 30)) == {0}
    assert ends.min() >= 600
