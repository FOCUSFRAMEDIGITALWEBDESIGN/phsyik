"""Strategy library (single-instrument, event-driven).

All signals are computed causally in ``prepare`` and read at the decision bar's
close; execution happens at the next bar's open in the engine.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..backtest.engine import Action, PositionState, Strategy
from ..data.calendar import anchor_mask
from ..data.events import shock_bars
from ..features.indicators import (atr, bollinger, ema, highest, keltner, lowest, rolling_percentile,
                                   session_vwap, true_range, zscore)


def _hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


# =============================================================================== Multi-speed momentum
class MultiSpeedMomentum(Strategy):
    """Momentum(n) = (P_t - P_{t-n}) / ATR(n) at three speeds (fast/medium/slow).

    Entry when all three speeds agree in sign, the composite exceeds ``entry_z``
    and volatility is expanding (ATR_fast / ATR_slow > ``vol_expansion``).
    Multi-timeframe confirmation: price on the correct side of a slow EMA.
    Exit: composite sign flips, or chandelier trailing stop at ``trail_atr`` x ATR.
    ``speed`` scales all lookbacks (speed=3 -> three times faster).
    """
    name = "multi_speed_momentum"
    intraday = False
    every_bar_in_position = True

    def __init__(self, fast: int = 12, medium: int = 48, slow: int = 192, speed: float = 1.0,
                 entry_z: float = 1.0, vol_expansion: float = 1.0, trail_atr: float = 3.0,
                 htf_ema: int = 400, allow_short: bool = True):
        super().__init__(fast=fast, medium=medium, slow=slow, speed=speed, entry_z=entry_z,
                         vol_expansion=vol_expansion, trail_atr=trail_atr, htf_ema=htf_ema, allow_short=allow_short)

    def prepare(self, bars):
        p = self.params
        s = p["speed"]
        n = [max(2, int(round(p[k] / s))) for k in ("fast", "medium", "slow")]
        h, l, c = bars["high"], bars["low"], bars["close"]
        moms = [(c - c.shift(k)) / atr(h, l, c, k) for k in n]
        M = pd.concat(moms, axis=1)
        self.agree = np.sign(M).nunique(axis=1).eq(1) & M.notna().all(axis=1)
        self.comp = M.mean(axis=1).to_numpy()
        self.sign = np.sign(self.comp)
        self.agree = self.agree.to_numpy()
        a_f, a_s = atr(h, l, c, n[0]), atr(h, l, c, n[2])
        self.vexp = (a_f / a_s).to_numpy()
        self.atr = atr(h, l, c, n[1]).to_numpy()
        e = ema(c, max(10, int(p["htf_ema"] / s)))
        self.htf = np.sign(c - e).to_numpy()
        self.close = c.to_numpy()
        self.high = h.to_numpy()
        self.low = l.to_numpy()
        self._mask = np.isfinite(self.comp) & np.isfinite(self.atr) & np.isfinite(self.vexp)

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st: PositionState):
        p = self.params
        comp, a = self.comp[i], self.atr[i]
        if not np.isfinite(comp) or not np.isfinite(a):
            return None
        if st.qty == 0:
            if self.agree[i] and abs(comp) > p["entry_z"] and self.vexp[i] > p["vol_expansion"] and self.htf[i] == self.sign[i]:
                d = int(self.sign[i])
                if d < 0 and not p["allow_short"]:
                    return None
                stop = self.close[i] - d * p["trail_atr"] * a
                return Action(target=float(d), stop=stop, tag="mom_entry")
            return None
        d = st.side
        if np.sign(comp) == -d:
            return Action(target=0.0, tag="mom_flip_exit")
        # chandelier trail
        if d > 0:
            new = st.high_since_entry - p["trail_atr"] * a
            if not np.isfinite(st.stop) or new > st.stop:
                return Action(stop=new)
        else:
            new = st.low_since_entry + p["trail_atr"] * a
            if not np.isfinite(st.stop) or new < st.stop:
                return Action(stop=new)
        return None


# =============================================================================== Volatility compression
class VolatilityCompression(Strategy):
    """Breakout after volatility contraction.

    Compression: Bollinger width percentile (trailing ``pct_window``) below
    ``bbw_pct`` AND ATR(short)/ATR(long) below ``atr_ratio`` (or a BB-inside-KC
    squeeze). Entry on a close outside the ``range_n``-bar consolidation range
    within ``arm_bars`` bars after compression. Stop: opposite side of the range
    (capped at ``max_stop_atr`` ATR); target ``rr`` x risk; time stop.
    """
    name = "volatility_compression"
    intraday = False
    every_bar_in_position = True

    def __init__(self, bb_n: int = 20, pct_window: int = 500, bbw_pct: float = 0.15, atr_short: int = 10,
                 atr_long: int = 100, atr_ratio: float = 0.8, range_n: int = 20, arm_bars: int = 10,
                 rr: float = 2.0, max_stop_atr: float = 3.0, max_hold: int = 96, use_squeeze: bool = False):
        super().__init__(bb_n=bb_n, pct_window=pct_window, bbw_pct=bbw_pct, atr_short=atr_short, atr_long=atr_long,
                         atr_ratio=atr_ratio, range_n=range_n, arm_bars=arm_bars, rr=rr, max_stop_atr=max_stop_atr,
                         max_hold=max_hold, use_squeeze=use_squeeze)

    def prepare(self, bars):
        p = self.params
        h, l, c = bars["high"], bars["low"], bars["close"]
        bb = bollinger(c, p["bb_n"])
        bbw_pct = rolling_percentile(bb["width"], p["pct_window"])
        ar = atr(h, l, c, p["atr_short"]) / atr(h, l, c, p["atr_long"])
        if p["use_squeeze"]:
            kc = keltner(h, l, c, p["bb_n"])
            comp = (bb["upper"] < kc["upper"]) & (bb["lower"] > kc["lower"])
        else:
            comp = (bbw_pct < p["bbw_pct"]) & (ar < p["atr_ratio"])
        armed = comp.astype(float).rolling(p["arm_bars"], min_periods=1).max().astype(bool)
        # consolidation range excludes the current bar (strictly past)
        self.rng_hi = highest(h, p["range_n"]).shift(1).to_numpy()
        self.rng_lo = lowest(l, p["range_n"]).shift(1).to_numpy()
        self.armed = armed.to_numpy()
        self.atr = atr(h, l, c, p["atr_long"]).to_numpy()
        self.close = c.to_numpy()
        self._mask = np.isfinite(self.rng_hi) & np.isfinite(self.atr)

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st):
        p = self.params
        if st.qty != 0:
            if i - st.entry_index >= p["max_hold"]:
                return Action(target=0.0, tag="time_exit")
            return None
        if not self.armed[i]:
            return None
        c, hi, lo, a = self.close[i], self.rng_hi[i], self.rng_lo[i], self.atr[i]
        if c > hi:
            risk = min(c - lo, p["max_stop_atr"] * a)
            return Action(target=1.0, stop=c - risk, take_profit=c + p["rr"] * risk, tag="squeeze_long")
        if c < lo:
            risk = min(hi - c, p["max_stop_atr"] * a)
            return Action(target=-1.0, stop=c + risk, take_profit=c - p["rr"] * risk, tag="squeeze_short")
        return None


# =============================================================================== ATR candle breakout
class ATRCandleBreakout(Strategy):
    """Impulse-candle trend continuation.

    TR = max(H-L, |H-C_prev|, |L-C_prev|); ImpulseRatio = (H-L)/ATR_{t-1};
    BodyRatio = |C-O|/(H-L). Enter in the candle's direction when ImpulseRatio >
    ``impulse`` and BodyRatio > ``body``. Initial stop at the impulse candle's
    opposite extreme (or ``stop_atr`` ATR); chandelier trailing exit at
    ``chandelier`` x ATR from the extreme since entry. No profit target: the
    design accepts a low hit rate in exchange for a right-skewed payoff.
    """
    name = "atr_candle_breakout"
    intraday = False
    every_bar_in_position = True

    def __init__(self, atr_n: int = 20, impulse: float = 2.0, body: float = 0.7, chandelier: float = 3.0,
                 stop_mode: str = "candle", stop_atr: float = 1.5, max_hold: int = 500, allow_short: bool = True):
        super().__init__(atr_n=atr_n, impulse=impulse, body=body, chandelier=chandelier, stop_mode=stop_mode,
                         stop_atr=stop_atr, max_hold=max_hold, allow_short=allow_short)

    def prepare(self, bars):
        p = self.params
        o, h, l, c = bars["open"], bars["high"], bars["low"], bars["close"]
        a = atr(h, l, c, p["atr_n"])
        prev_atr = a.shift(1)
        rng = (h - l)
        self.impulse = (rng / prev_atr).to_numpy()
        self.body = ((c - o).abs() / rng.replace(0, np.nan)).to_numpy()
        self.dir = np.sign(c - o).to_numpy()
        self.atr = a.to_numpy()
        self.h, self.l, self.c = h.to_numpy(), l.to_numpy(), c.to_numpy()
        self._mask = np.isfinite(self.impulse) & np.isfinite(self.atr)

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st):
        p = self.params
        a = self.atr[i]
        if st.qty == 0:
            if self.impulse[i] > p["impulse"] and self.body[i] > p["body"]:
                d = int(self.dir[i])
                if d == 0 or (d < 0 and not p["allow_short"]):
                    return None
                if p["stop_mode"] == "candle":
                    stop = self.l[i] if d > 0 else self.h[i]
                else:
                    stop = self.c[i] - d * p["stop_atr"] * a
                return Action(target=float(d), stop=stop, tag="impulse")
            return None
        if i - st.entry_index >= p["max_hold"]:
            return Action(target=0.0, tag="time_exit")
        if st.qty > 0:
            new = st.high_since_entry - p["chandelier"] * a
            if new > st.stop:
                return Action(stop=new)
        else:
            new = st.low_since_entry + p["chandelier"] * a
            if new < st.stop:
                return Action(stop=new)
        return None


# =============================================================================== Opening range breakout
class OpeningRangeBreakout(Strategy):
    """ORB on RTH bars. ``mode='breakout'``: first close beyond the opening range
    after it is formed. ``mode='first_candle'``: trade in the direction of the
    opening-range candle (Zarattini & Aziz style). Stop = ``stop_atr_frac`` x
    daily ATR(14) from entry (or the opposite side of the range); exit at close."""
    name = "opening_range_breakout"
    intraday = True

    def __init__(self, or_minutes: int = 15, mode: str = "breakout", stop_atr_frac: float = 0.1,
                 stop_mode: str = "atr", session_open: str = "09:30", last_entry: str = "12:00",
                 target_r: float | None = None):
        super().__init__(or_minutes=or_minutes, mode=mode, stop_atr_frac=stop_atr_frac, stop_mode=stop_mode,
                         session_open=session_open, last_entry=last_entry, target_r=target_r)

    def prepare(self, bars):
        p = self.params
        mod = bars["minute_of_day"].to_numpy()
        j = mod - _hm(p["session_open"])  # minutes since open at bar start
        tday = pd.DatetimeIndex(bars["tday"])
        codes = pd.factorize(tday)[0]
        in_or = (j >= 0) & (j < p["or_minutes"])
        df = pd.DataFrame({"code": codes, "h": bars["high"].to_numpy(), "l": bars["low"].to_numpy(),
                           "o": bars["open"].to_numpy(), "c": bars["close"].to_numpy()})
        g = df[in_or].groupby("code")
        orh, orl = g["h"].max(), g["l"].min()
        oro, orc = g["o"].first(), g["c"].last()
        self.or_hi = orh.reindex(codes).to_numpy()
        self.or_lo = orl.reindex(codes).to_numpy()
        self.or_dir = np.sign(orc - oro).reindex(codes).to_numpy()
        # daily ATR(14) from completed prior sessions
        d = df.groupby("code").agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
        datr = atr(d["h"], d["l"], d["c"], 14).shift(1)
        self.datr = datr.reindex(codes).to_numpy()
        self.c = df["c"].to_numpy()
        self.j = j
        le = _hm(p["last_entry"]) - _hm(p["session_open"])
        formed = j >= p["or_minutes"] - 1
        self._mask = formed & (j <= le) & np.isfinite(self.datr) & np.isfinite(self.or_hi)
        self.codes = codes
        self.first_decision = (j == p["or_minutes"] - 1)

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st):
        p = self.params
        if st.qty != 0:
            return None
        if getattr(self, "_traded_day", None) == self.codes[i]:
            return None
        c, hi, lo = self.c[i], self.or_hi[i], self.or_lo[i]
        d = 0
        if p["mode"] == "first_candle":
            if self.first_decision[i]:
                d = int(self.or_dir[i])
        else:
            d = 1 if c > hi else (-1 if c < lo else 0)
        if d == 0:
            return None
        self._traded_day = self.codes[i]
        risk = p["stop_atr_frac"] * self.datr[i] if p["stop_mode"] == "atr" else (c - lo if d > 0 else hi - c)
        tp = c + d * p["target_r"] * risk if p["target_r"] else None
        return Action(target=float(d), stop=c - d * risk, take_profit=tp, tag=f"orb_{p['mode']}")


# =============================================================================== Mean reversion / VWAP reversion
class IntradayMeanReversion(Strategy):
    """Fade intraday extremes relative to the session VWAP (TWAP proxy without volume).

    z = (P - VWAP) / rolling std of (P - VWAP). Enter against |z| > ``entry_z``;
    exit at |z| < ``exit_z`` or after ``max_hold`` bars; protective stop at
    ``stop_z`` (in price units of the deviation std)."""
    name = "intraday_mean_reversion"
    intraday = True
    every_bar_in_position = True

    def __init__(self, z_window: int = 60, entry_z: float = 2.5, exit_z: float = 0.5, stop_z: float = 4.0,
                 max_hold: int = 60, anchor: str = "vwap", min_bar_of_session: int = 30):
        super().__init__(z_window=z_window, entry_z=entry_z, exit_z=exit_z, stop_z=stop_z, max_hold=max_hold,
                         anchor=anchor, min_bar_of_session=min_bar_of_session)

    def prepare(self, bars):
        p = self.params
        c = bars["close"]
        ref = session_vwap(bars) if p["anchor"] == "vwap" else c.rolling(p["z_window"]).mean()
        dev = c - ref
        sd = dev.rolling(p["z_window"], min_periods=p["z_window"]).std()
        self.z = (dev / sd).to_numpy()
        self.sd = sd.to_numpy()
        self.c = c.to_numpy()
        tday = pd.DatetimeIndex(bars["tday"])
        pos_in_sess = pd.Series(1, index=bars.index).groupby(pd.factorize(tday)[0]).cumsum().to_numpy()
        self._mask = np.isfinite(self.z) & (pos_in_sess > p["min_bar_of_session"])

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st):
        p = self.params
        z = self.z[i]
        if not np.isfinite(z):
            return None
        if st.qty == 0:
            if z > p["entry_z"]:
                return Action(target=-1.0, stop=self.c[i] + (p["stop_z"] - z) * self.sd[i], tag="fade_high")
            if z < -p["entry_z"]:
                return Action(target=1.0, stop=self.c[i] - (p["stop_z"] + z) * self.sd[i], tag="fade_low")
            return None
        if abs(z) < p["exit_z"] or i - st.entry_index >= p["max_hold"]:
            return Action(target=0.0, tag="revert_exit")
        return None


# =============================================================================== London fix reversal
class FixReversal(Strategy):
    """Fade the pre-fix move after a benchmark fix (gold PM auction 15:00 London,
    WM/R FX fix 16:00 London). If |return over the ``pre`` minutes before the fix|
    exceeds ``min_move_sd`` trailing stdevs, enter against it at the fix and hold
    ``hold`` minutes."""
    name = "fix_reversal"
    intraday = False
    every_bar_in_position = True

    def __init__(self, anchor: str = "gold_pm_fix", pre: int = 30, hold: int = 60, min_move_sd: float = 1.0,
                 direction: str = "fade"):
        super().__init__(anchor=anchor, pre=pre, hold=hold, min_move_sd=min_move_sd, direction=direction)

    def prepare(self, bars):
        p = self.params
        c = np.log(bars["close"])
        pre_ret = c - c.shift(p["pre"])
        sd = pre_ret.rolling(20 * 1440, min_periods=5000).std()
        # decision at the close of the bar *ending* at the fix time => bar starting one minute before
        fix = anchor_mask(bars.index + pd.Timedelta(minutes=1), p["anchor"])
        self.z = (pre_ret / sd).to_numpy()
        self._mask = fix & np.isfinite(self.z)
        self.ts = bars.index.as_unit("ns").asi8

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st):
        p = self.params
        if st.qty != 0:
            if (self.ts[i] - self.ts[st.entry_index]) / 6e10 + 1 >= p["hold"]:
                return Action(target=0.0, tag="time_exit")
            return None
        if not self._mask[i] or abs(self.z[i]) < p["min_move_sd"]:
            return None
        d = -np.sign(self.z[i]) if p["direction"] == "fade" else np.sign(self.z[i])
        return Action(target=float(d), tag="fix_trade")


# =============================================================================== post-news momentum
class PostNewsMomentum(Strategy):
    """After an abnormal ("news-like") bar detected causally from the minute-of-day
    volatility profile, wait ``delay`` minutes and trade in the direction of the
    cumulative move since the shock; hold ``hold`` minutes."""
    name = "post_news_momentum"
    intraday = True
    every_bar_in_position = True

    def __init__(self, z: float = 6.0, delay: int = 5, hold: int = 30, min_follow_sd: float = 0.0,
                 direction: str = "follow"):
        super().__init__(z=z, delay=delay, hold=hold, min_follow_sd=min_follow_sd, direction=direction)

    def prepare(self, bars):
        p = self.params
        sh = shock_bars(bars, lookback_days=40, z=p["z"]).to_numpy()
        c = np.log(bars["close"].to_numpy())
        n = len(c)
        sig = np.zeros(n)
        idx = np.flatnonzero(sh)
        d = p["delay"]
        for i in idx:
            k = i + d
            if k < n and i >= 1:
                mv = c[k] - c[i - 1]
                sig[k] = np.sign(mv)
        self.sig = sig
        self.ts = bars.index.as_unit("ns").asi8
        self._mask = sig != 0

    def decision_mask(self):
        return self._mask

    def on_bar(self, i, st):
        p = self.params
        if st.qty != 0:
            if (self.ts[i] - self.ts[st.entry_index]) / 6e10 + 1 >= p["hold"]:
                return Action(target=0.0, tag="time_exit")
            return None
        if self.sig[i] == 0:
            return None
        d = self.sig[i] if p["direction"] == "follow" else -self.sig[i]
        return Action(target=float(d), tag="news_follow")


REGISTRY = {
    "multi_speed_momentum": MultiSpeedMomentum,
    "volatility_compression": VolatilityCompression,
    "atr_candle_breakout": ATRCandleBreakout,
    "opening_range_breakout": OpeningRangeBreakout,
    "intraday_mean_reversion": IntradayMeanReversion,
    "fix_reversal": FixReversal,
    "post_news_momentum": PostNewsMomentum,
}
