"""Dynamic Noise Band intraday momentum.

Independent implementation of the idea in Zarattini, Aziz & Barbon (2024),
"Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)",
Swiss Finance Institute Research Paper No. 24-97.

For trading day d and minute j after the open (bar *ending* at minute j):

    move_{d,j}  = |Close_{d,j} / Open_d - 1|
    sigma_{d,j} = mean_{i=1..L} move_{d-i, j}          (L = 14 past days, strictly past)
    UB_{d,j}    = max(Open_d, Close_{d-1}) * (1 + k * sigma_{d,j})
    LB_{d,j}    = min(Open_d, Close_{d-1}) * (1 - k * sigma_{d,j})

Signals are evaluated on a fixed time grid (default every 30 minutes from
10:00 to 15:30 local exchange time). Long above UB, short below LB. Exits:
price back inside the band (``stop_mode='band'``), or the paper's trailing
variant ``max(UB, VWAP)`` for longs / ``min(LB, VWAP)`` for shorts
(``stop_mode='vwap'``). Everything is closed at the session close.

Sizing: volatility targeting, leverage = min(max_lev, target_vol / sigma_daily)
with sigma_daily the std of the previous ``vol_lookback`` daily close-to-close
returns (known before the open).

Data caveat: the index CFD stream has no volume, so "VWAP" falls back to the
session TWAP of the typical price (flagged in results as ``vwap_proxy``).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..backtest.engine import Action, PositionState, Strategy
from ..features.indicators import session_vwap


class NoiseBand(Strategy):
    name = "noise_band"
    intraday = True

    def __init__(self, lookback_days: int = 14, k: float = 1.0, grid_min: int = 30,
                 first_check: str = "10:00", last_entry: str = "15:30", stop_mode: str = "vwap",
                 sizing: str = "vol_target", target_vol: float = 0.02, max_leverage: float = 4.0,
                 vol_lookback: int = 14, allow_short: bool = True, session_open: str = "09:30"):
        super().__init__(lookback_days=lookback_days, k=k, grid_min=grid_min, first_check=first_check,
                         last_entry=last_entry, stop_mode=stop_mode, sizing=sizing, target_vol=target_vol,
                         max_leverage=max_leverage, vol_lookback=vol_lookback, allow_short=allow_short,
                         session_open=session_open)

    @staticmethod
    def _hm(s: str) -> int:
        h, m = s.split(":")
        return int(h) * 60 + int(m)

    def prepare(self, bars: pd.DataFrame) -> None:
        p = self.params
        n = len(bars)
        open_min = self._hm(p["session_open"])
        mod = bars["minute_of_day"].to_numpy()
        j = mod - open_min + 1  # minutes elapsed at bar close
        tday = pd.DatetimeIndex(bars["tday"])
        d_codes, days = pd.factorize(tday)
        close = bars["close"].to_numpy(float)
        opn = bars["open"].to_numpy(float)

        # day open (first bar of session) and previous session close
        first = np.r_[True, d_codes[1:] != d_codes[:-1]]
        last = np.r_[d_codes[1:] != d_codes[:-1], True]
        day_open = opn[first]
        day_close = close[last]
        day_first_j = j[first]
        prev_close = np.r_[np.nan, day_close[:-1]]

        # (days x minutes) matrix of |C/O - 1|, forward-filled within the day
        n_days = len(days)
        max_j = int(max(j.max(), 1))
        mat = np.full((n_days, max_j + 1), np.nan)
        valid = (j >= 1) & (j <= max_j)
        mat[d_codes[valid], j[valid]] = np.abs(close[valid] / day_open[d_codes[valid]] - 1.0)
        mat = pd.DataFrame(mat).ffill(axis=1).to_numpy()
        L = p["lookback_days"]
        sig_mat = (pd.DataFrame(mat).rolling(L, min_periods=L).mean().shift(1)).to_numpy()
        sigma = np.full(n, np.nan)
        sigma[valid] = sig_mat[d_codes[valid], j[valid]]

        o_d = day_open[d_codes]
        pc_d = prev_close[d_codes]
        upper_ref = np.fmax(o_d, pc_d)
        lower_ref = np.fmin(o_d, pc_d)
        k = p["k"]
        self.ub = upper_ref * (1 + k * sigma)
        self.lb = lower_ref * (1 - k * sigma)
        self.close = close
        self.vwap = session_vwap(bars).to_numpy(float)
        self.vwap_proxy = bool(bars["volume"].isna().all() or (bars["volume"].fillna(0) <= 0).all())

        # volatility-target leverage per day (from strictly past daily returns)
        dret = pd.Series(day_close).pct_change()
        dvol = dret.rolling(p["vol_lookback"], min_periods=p["vol_lookback"]).std(ddof=1).shift(1).to_numpy()
        if p["sizing"] == "vol_target":
            lev = np.minimum(p["max_leverage"], p["target_vol"] / dvol)
        else:
            lev = np.full(n_days, 1.0)
        self.lev = np.nan_to_num(lev, nan=0.0)[d_codes]

        grid = p["grid_min"]
        fc = self._hm(p["first_check"]) - open_min
        le = self._hm(p["last_entry"]) - open_min
        on_grid = (j % grid == 0) & (j >= fc)
        self.can_enter = on_grid & (j <= le)
        # decisions also on grid after last_entry (exit management), all require valid bands
        self._mask = on_grid & np.isfinite(self.ub) & np.isfinite(self.lb)
        self.day_first_j = day_first_j
        self.days = days

    def decision_mask(self) -> np.ndarray:
        return self._mask

    def _stop_level(self, i: int, side: int) -> float:
        mode = self.params["stop_mode"]
        if side > 0:
            return max(self.ub[i], self.vwap[i]) if mode == "vwap" else self.ub[i]
        return min(self.lb[i], self.vwap[i]) if mode == "vwap" else self.lb[i]

    def on_bar(self, i: int, st: PositionState) -> Action | None:
        px = self.close[i]
        ub, lb, lev = self.ub[i], self.lb[i], self.lev[i]
        short_ok = self.params["allow_short"]
        if lev <= 0:
            return Action(target=0.0, tag="no_vol") if st.qty != 0 else None
        if st.qty == 0:
            if not self.can_enter[i]:
                return None
            if px > ub:
                return Action(target=lev, tag="long_breakout")
            if short_ok and px < lb:
                return Action(target=-lev, tag="short_breakout")
            return None
        if st.qty > 0:
            if short_ok and px < lb and self.can_enter[i]:
                return Action(target=-lev, tag="flip_short")
            if px < self._stop_level(i, +1):
                return Action(target=0.0, tag="trail_exit")
            return None
        if px > ub and self.can_enter[i]:
            return Action(target=lev, tag="flip_long")
        if px > self._stop_level(i, -1):
            return Action(target=0.0, tag="trail_exit")
        return None
