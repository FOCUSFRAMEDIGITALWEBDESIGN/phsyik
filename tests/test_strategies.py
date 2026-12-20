import numpy as np
import pandas as pd

from quant_engine.backtest.engine import Backtester, BacktestConfig
from quant_engine.strategies.library import ATRCandleBreakout, FixReversal, PostNewsMomentum

from .conftest import make_bars


def test_time_exit_uses_minutes_not_microseconds(zero_cost_inst):
    # 3 days of 1-minute bars (London time anchors); index stored with microsecond unit as in parquet
    idx = pd.date_range("2024-03-04 00:00", periods=3 * 1440, freq="1min", tz="UTC").as_unit("us")
    rng = np.random.default_rng(0)
    c = 2000 * np.exp(np.cumsum(rng.normal(0, 3e-4, len(idx))))
    bars = make_bars(c, start=str(idx[0]))
    bars.index = idx
    bars["tday"] = idx.tz_convert("America/New_York").normalize().tz_localize(None)
    s = FixReversal(anchor="gold_pm_fix", pre=30, hold=45, min_move_sd=0.0)
    # small history: relax the rolling-std warm-up for the test
    s.prepare = _patched_prepare(s, bars)
    res = Backtester(bars, zero_cost_inst, BacktestConfig()).run(s)
    assert len(res.trades) >= 1
    held = (res.trades["exit_time"] - res.trades["entry_time"]).dt.total_seconds() / 60
    assert (held <= 46).all() and (held >= 44).all()


def _patched_prepare(s, bars):
    orig = FixReversal.prepare

    def prep(b):
        orig(s, b)
        c = np.log(b["close"])
        pre_ret = (c - c.shift(30)).to_numpy()
        s.z = np.where(np.isfinite(pre_ret), np.sign(pre_ret) * 2.0, np.nan)
        from quant_engine.data.calendar import anchor_mask
        s._mask = anchor_mask(b.index + pd.Timedelta(minutes=1), "gold_pm_fix") & np.isfinite(s.z)
    return prep


def test_atr_breakout_impulse_detection(zero_cost_inst):
    c = [100.0] * 30 + [104.0] + [104.5] * 10
    o = [100.0] * 30 + [100.2] + [104.0] + [104.5] * 9
    h = [100.5] * 30 + [104.2] + [104.6] * 10
    l = [99.5] * 30 + [100.1] + [103.9] * 10
    bars = make_bars(c, opens=o, highs=h, lows=l)
    s = ATRCandleBreakout(atr_n=10, impulse=2.0, body=0.7)
    res = Backtester(bars, zero_cost_inst, BacktestConfig()).run(s)
    assert len(res.trades) == 1 and res.trades.iloc[0].side == 1
    assert res.trades.iloc[0].entry_time == bars.index[31]
