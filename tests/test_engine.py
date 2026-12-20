import numpy as np
import pandas as pd
import pytest

from quant_engine.backtest.engine import Action, Backtester, BacktestConfig, Strategy

from .conftest import make_bars


class Scripted(Strategy):
    """Emits pre-scripted actions at given bar indices."""
    name = "scripted"

    def __init__(self, script: dict, intraday=True, every_bar=False):
        super().__init__()
        self.script = script
        self.intraday = intraday
        self.every_bar_in_position = every_bar

    def prepare(self, bars):
        self.n = len(bars)

    def decision_mask(self):
        m = np.zeros(self.n, bool)
        m[list(self.script)] = True
        return m

    def on_bar(self, i, st):
        return self.script.get(i)


def test_long_trade_fills_next_open_zero_cost(zero_cost_inst):
    closes = [100, 101, 102, 103, 104, 105, 106]
    bars = make_bars(closes)
    s = Scripted({1: Action(target=1.0), 4: Action(target=0.0)})
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000)).run(s)
    t = res.trades.iloc[0]
    # decision at close of bar1 -> fill at open of bar2 = close of bar1 = 101
    assert t.entry_price == pytest.approx(101)
    # exit decided at bar4 close -> open of bar5 = 104
    assert t.exit_price == pytest.approx(104)
    qty = 1000 / 101
    assert t.pnl == pytest.approx(qty * 3)
    assert res.daily["equity"].iloc[-1] == pytest.approx(1000 + qty * 3)


def test_costs_applied_both_sides(cost_inst):
    closes = [100.0] * 10
    bars = make_bars(closes)
    s = Scripted({1: Action(target=1.0), 5: Action(target=0.0)})
    res = Backtester(bars, cost_inst, BacktestConfig(initial_equity=10_000)).run(s)
    t = res.trades.iloc[0]
    assert t.entry_price == pytest.approx(100 + 0.1 + 0.1)  # half spread + slippage
    assert t.exit_price == pytest.approx(100 - 0.1 - 0.1)
    assert t.pnl < 0
    # commission 10 bp per side on notional
    qty = 10_000 / 100
    expected = qty * (t.exit_price - t.entry_price) - 1e-3 * qty * (t.entry_price + t.exit_price)
    assert t.pnl == pytest.approx(expected, rel=1e-9)
    assert res.daily["equity"].iloc[-1] == pytest.approx(10_000 + expected)


def test_stop_gap_fills_at_open(zero_cost_inst):
    closes = [100, 100, 100, 100, 90, 90]
    opens = [100, 100, 100, 100, 91, 90]   # gap below stop at bar 4
    lows = [99, 99, 99, 99, 89, 89]
    bars = make_bars(closes, opens=opens, lows=lows, highs=[101] * 6)
    s = Scripted({0: Action(target=1.0, stop=95.0)})
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000)).run(s)
    t = res.trades.iloc[0]
    assert t.exit_reason == "stop"
    assert t.exit_price == pytest.approx(91.0)   # gap: worse than the stop level


def test_stop_inside_bar(zero_cost_inst):
    closes = [100, 100, 100, 97, 97]
    lows = [99, 99, 99, 94, 96]
    bars = make_bars(closes, lows=lows, highs=[101] * 5)
    s = Scripted({0: Action(target=1.0, stop=95.0)})
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000)).run(s)
    assert res.trades.iloc[0].exit_price == pytest.approx(95.0)


def test_short_take_profit(zero_cost_inst):
    closes = [100, 100, 99, 97, 96]
    bars = make_bars(closes, highs=[100.5] * 5, lows=[99, 99, 98, 96, 95])
    s = Scripted({0: Action(target=-1.0, take_profit=96.5)})
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000)).run(s)
    t = res.trades.iloc[0]
    assert t.exit_reason == "target" and t.side == -1
    assert t.exit_price == pytest.approx(96.5)
    assert t.pnl == pytest.approx(1000 / 100 * 3.5)


def test_intraday_flat_at_session_end_and_no_overnight_entry(zero_cost_inst):
    # two sessions of 3 bars each
    closes = [100, 101, 102, 110, 111, 112]
    days = ["2024-01-02"] * 3 + ["2024-01-03"] * 3
    bars = make_bars(closes, days=days)
    s = Scripted({0: Action(target=1.0), 2: Action(target=1.0)})  # second order would execute next day
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000)).run(s)
    assert len(res.trades) == 1
    t = res.trades.iloc[0]
    assert t.exit_reason == "session_close" and t.exit_price == pytest.approx(102)


def test_flip_long_to_short(zero_cost_inst):
    closes = [100, 101, 102, 101, 100, 99]
    bars = make_bars(closes)
    s = Scripted({0: Action(target=1.0), 2: Action(target=-1.0), 4: Action(target=0.0)})
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000)).run(s)
    assert list(res.trades.side) == [1, -1]
    eq_end = res.daily["equity"].iloc[-1]
    pnl = res.trades.pnl.sum()
    assert eq_end == pytest.approx(1000 + pnl)


def test_latency_delays_fill(zero_cost_inst):
    closes = [100, 101, 102, 103, 104, 105]
    bars = make_bars(closes)
    s = Scripted({0: Action(target=1.0)}, intraday=False)
    res = Backtester(bars, zero_cost_inst, BacktestConfig(initial_equity=1000, latency_bars=2)).run(s)
    assert res.trades.iloc[0].entry_price == pytest.approx(102)  # open of bar 3 == close of bar 2


def test_equity_curve_matches_trade_pnl_with_costs(cost_inst):
    rng = np.random.default_rng(1)
    closes = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, 400)))
    bars = make_bars(closes)
    script = {i: Action(target=float(rng.choice([-1, 0, 1]))) for i in range(0, 390, 13)}
    res = Backtester(bars, cost_inst, BacktestConfig(initial_equity=5000)).run(Scripted(script))
    assert res.daily["equity"].iloc[-1] == pytest.approx(5000 + res.trades.pnl.sum(), rel=1e-9)
