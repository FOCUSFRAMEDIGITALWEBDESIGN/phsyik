"""Causal intraday condition features for the conditional-probability scanner.

All features at bar t use information up to the close of bar t.
Continuous features are discretised into terciles using thresholds estimated on
the *discovery* sample only (passed in), so that the validation sample is not
used to define conditions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..data.calendar import session_label
from ..data.events import shock_bars
from ..data.instruments import get_instrument
from ..features.indicators import efficiency_ratio

RELATED = {"SPX500": "NDX100", "NDX100": "SPX500", "DAX40": "SPX500", "XAUUSD": "EURUSD",
           "EURUSD": "GBPUSD", "GBPUSD": "EURUSD", "BTCUSD": "ETHUSD", "ETHUSD": "BTCUSD"}

CONTINUOUS = ["mom30", "mom60", "vel5", "accel", "trend_er", "rvol_pct", "range_atr", "xasset_mom60", "gap",
              "volume_pct"]
CATEGORICAL = ["hour", "weekday", "month", "session", "shock15"]


def build_features(bars: pd.DataFrame, symbol: str, related: pd.DataFrame | None = None) -> pd.DataFrame:
    """bars: 1-minute bars with session annotations (load_bars output)."""
    inst = get_instrument(symbol)
    c = bars["close"]
    lr = np.log(c).diff()
    f = pd.DataFrame(index=bars.index)
    loc = pd.DatetimeIndex(bars["local"])
    f["hour"] = loc.hour
    f["weekday"] = loc.weekday
    f["month"] = loc.month
    f["session"] = session_label(bars.index)
    f["tday"] = bars["tday"].to_numpy()
    f["mom30"] = np.log(c / c.shift(30))
    f["mom60"] = np.log(c / c.shift(60))
    f["vel5"] = np.log(c / c.shift(5))
    f["accel"] = f["vel5"] - f["vel5"].shift(5)
    f["trend_er"] = efficiency_ratio(c, 60)
    rv = lr.rolling(60, min_periods=30).std()
    # volatility percentile vs same instrument over the trailing ~20 trading days
    f["rvol_pct"] = rv.rolling(20 * 390, min_periods=2000).rank(pct=True)
    tr = (bars["high"] - bars["low"])
    f["range_atr"] = tr.rolling(5).mean() / tr.rolling(390, min_periods=100).mean()
    # gap: first bar of the trading day vs previous trading day's last close
    tday = pd.DatetimeIndex(bars["tday"])
    first = np.r_[True, tday[1:] != tday[:-1]]
    day_open = pd.Series(np.where(first, bars["open"].to_numpy(), np.nan), index=bars.index).ffill()
    prev_close = pd.Series(np.where(np.r_[tday[1:] != tday[:-1], True], c.to_numpy(), np.nan),
                           index=bars.index).shift(1).ffill()
    prev_close_at_open = pd.Series(np.where(first, prev_close.to_numpy(), np.nan), index=bars.index).ffill()
    f["gap"] = np.log(day_open / prev_close_at_open)
    if inst.has_volume and bars["volume"].notna().any():
        v = bars["volume"].rolling(15).sum()
        f["volume_pct"] = v.rolling(20 * 1440, min_periods=2000).rank(pct=True)
    else:
        f["volume_pct"] = np.nan
    if related is not None:
        rc = related["close"].reindex(bars.index, method="ffill", tolerance=pd.Timedelta("5min"))
        f["xasset_mom60"] = np.log(rc / rc.shift(60))
    else:
        f["xasset_mom60"] = np.nan
    sh = shock_bars(bars, lookback_days=40, z=6.0)
    f["shock15"] = sh.rolling(15, min_periods=1).max().astype(bool).astype(int)
    return f


def forward_returns(bars: pd.DataFrame, horizons=(1, 5, 15, 30, 60, 120), same_session: bool = True) -> pd.DataFrame:
    """Log return from close of bar t to close of bar t+h (in bars of 1 minute).

    If ``same_session`` the target is NaN when t+h falls into another trading
    day (no overnight leakage into intraday hypotheses)."""
    c = np.log(bars["close"].to_numpy())
    td = pd.factorize(pd.DatetimeIndex(bars["tday"]))[0]
    ts = bars.index.as_unit("ns").asi8
    out = {}
    for h in horizons:
        fr = np.full(len(c), np.nan)
        fr[:-h] = c[h:] - c[:-h]
        # require the target bar to be (close to) h minutes later: guards against data gaps
        dt = np.full(len(c), np.inf)
        dt[:-h] = (ts[h:] - ts[:-h]) / 6e10
        bad = dt > h * 1.5
        if same_session:
            sess_ok = np.zeros(len(c), bool)
            sess_ok[:-h] = td[h:] == td[:-h]
            bad |= ~sess_ok
        fr[bad] = np.nan
        out[f"fwd_{h}"] = fr
    return pd.DataFrame(out, index=bars.index)


def discretise(f: pd.DataFrame, discovery_mask: np.ndarray | None, cols=CONTINUOUS, q=(1 / 3, 2 / 3),
               thresholds: dict | None = None) -> pd.DataFrame:
    """Tercile labels L/M/H using thresholds from the discovery sample only
    (or pre-computed ``thresholds``). Thresholds are stored in ``out.attrs``."""
    out = f.copy()
    th_out = {}
    for col in cols:
        x = f[col]
        if x.isna().all():
            out[col] = np.nan
            continue
        th = np.asarray(thresholds[col]) if thresholds and col in thresholds else np.nanquantile(x[discovery_mask], q)
        th_out[col] = [float(th[0]), float(th[1])]
        lab = np.where(x <= th[0], "L", np.where(x <= th[1], "M", "H"))
        out[col] = pd.Series(lab, index=f.index).where(x.notna())
    out.attrs["thresholds"] = th_out
    return out
