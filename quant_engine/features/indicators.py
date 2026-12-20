"""Causal technical features. Every value at index t uses data up to and including bar t only.

To use a feature for a decision executed at t+1, it is legitimate to read it at t.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """TR = max(H-L, |H-C_prev|, |L-C_prev|)."""
    pc = close.shift(1)
    tr = pd.concat([high - low, (high - pc).abs(), (low - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = high.iloc[0] - low.iloc[0]
    return tr


def atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14, method: str = "wilder") -> pd.Series:
    tr = true_range(high, low, close)
    if method == "wilder":
        return tr.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    return tr.rolling(n, min_periods=n).mean()


def ema(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def sma(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(n, min_periods=n).mean()


def momentum_atr(close: pd.Series, high: pd.Series, low: pd.Series, n: int) -> pd.Series:
    """Momentum(n) = (P_t - P_{t-n}) / ATR(n)  (volatility-normalised momentum)."""
    return (close - close.shift(n)) / atr(high, low, close, n)


def velocity(close: pd.Series, n: int = 1) -> pd.Series:
    """Log-price velocity over n bars."""
    return np.log(close).diff(n) / n


def acceleration(close: pd.Series, n: int = 1) -> pd.Series:
    v = velocity(close, n)
    return v - v.shift(n)


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0) -> pd.DataFrame:
    m = sma(close, n)
    s = close.rolling(n, min_periods=n).std(ddof=0)
    up, lo = m + k * s, m - k * s
    return pd.DataFrame({"mid": m, "upper": up, "lower": lo, "width": (up - lo) / m,
                         "pctb": (close - lo) / (up - lo)})


def keltner(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 20, k: float = 1.5) -> pd.DataFrame:
    m = ema(close, n)
    a = atr(high, low, close, n)
    return pd.DataFrame({"mid": m, "upper": m + k * a, "lower": m - k * a})


def squeeze(high, low, close, n: int = 20, bb_k: float = 2.0, kc_k: float = 1.5) -> pd.Series:
    """True when Bollinger bands are inside Keltner channels (volatility compression)."""
    bb = bollinger(close, n, bb_k)
    kc = keltner(high, low, close, n, kc_k)
    return (bb["upper"] < kc["upper"]) & (bb["lower"] > kc["lower"])


def rolling_percentile(x: pd.Series, n: int) -> pd.Series:
    """Percentile rank of x_t within the trailing window (inclusive), in [0,1]."""
    return x.rolling(n, min_periods=max(20, n // 5)).rank(pct=True)


def realized_vol(close: pd.Series, n: int) -> pd.Series:
    return np.log(close).diff().rolling(n, min_periods=n).std(ddof=0)


def parkinson_vol(high: pd.Series, low: pd.Series, n: int) -> pd.Series:
    hl = np.log(high / low) ** 2
    return np.sqrt(hl.rolling(n, min_periods=n).mean() / (4 * np.log(2)))


def garman_klass_vol(o, h, l, c, n: int) -> pd.Series:
    v = 0.5 * np.log(h / l) ** 2 - (2 * np.log(2) - 1) * np.log(c / o) ** 2
    return np.sqrt(v.rolling(n, min_periods=n).mean().clip(lower=0))


def adx(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's ADX (trend strength, direction-agnostic)."""
    up = high.diff()
    dn = -low.diff()
    plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(high, low, close, n)
    pdi = 100 * pd.Series(plus_dm, index=high.index).ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * pd.Series(minus_dm, index=high.index).ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def efficiency_ratio(close: pd.Series, n: int) -> pd.Series:
    """Kaufman efficiency ratio |P_t - P_{t-n}| / sum|dP| in [0,1] (trend strength)."""
    num = (close - close.shift(n)).abs()
    den = close.diff().abs().rolling(n, min_periods=n).sum()
    return num / den.replace(0, np.nan)


def session_vwap(df: pd.DataFrame, session_col: str = "tday") -> pd.Series:
    """Intraday cumulative VWAP per session. Falls back to a cumulative TWAP of the
    typical price when volume is unavailable (quote data) - flagged by caller."""
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    vol = df["volume"]
    if vol.isna().all() or (vol.fillna(0) <= 0).all():
        w = pd.Series(1.0, index=df.index)
    else:
        w = vol.fillna(0.0)
    pv = (tp * w).groupby(df[session_col]).cumsum()
    vv = w.groupby(df[session_col]).cumsum()
    return pv / vv.replace(0, np.nan)


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def zscore(x: pd.Series, n: int) -> pd.Series:
    m = x.rolling(n, min_periods=n).mean()
    s = x.rolling(n, min_periods=n).std(ddof=0)
    return (x - m) / s.replace(0, np.nan)


def highest(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(n, min_periods=n).max()


def lowest(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(n, min_periods=n).min()
