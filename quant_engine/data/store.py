"""Bar storage (Parquet), resampling, session tagging and DuckDB access."""
from __future__ import annotations

from functools import lru_cache

import duckdb
import numpy as np
import pandas as pd

from ..config import BARS_DIR, DUCKDB_PATH, RAW_DIR
from .instruments import get_instrument

TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "2h": 120, "4h": 240}


@lru_cache(maxsize=16)
def _load_1m_cached(symbol: str) -> pd.DataFrame:
    path = BARS_DIR / f"{symbol}_1m.parquet"
    if not path.exists():
        from .sources import build_bars

        build_bars(symbol)
    df = pd.read_parquet(path)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    from .quality import drop_bad_periods

    return drop_bad_periods(df, symbol).reset_index(drop=True)


def load_bars(symbol: str, tf: str = "1m", start: str | None = None, end: str | None = None,
              rth_only: bool = False) -> pd.DataFrame:
    """Load bars indexed by UTC bar-start time with session annotations.

    Added columns: ``local`` (session-tz timestamp), ``tday`` (trading day,
    datetime64 date), ``minute_of_day`` (local minutes since midnight).
    """
    df = _load_1m_cached(symbol.upper()).copy()
    if start is not None:
        df = df[df["ts"] >= pd.Timestamp(start, tz="UTC")]
    if end is not None:
        df = df[df["ts"] < pd.Timestamp(end, tz="UTC")]
    df = df.set_index("ts")
    if tf != "1m":
        df = resample_bars(df, tf)
    df = annotate_sessions(df, symbol)
    if rth_only:
        df = df[df["in_rth"]]
        cal = exchange_days(symbol)
        if cal is not None:
            # keep only days on which the underlying cash market traded (drops CFD
            # quotes on exchange holidays); days outside the calendar coverage are kept
            td = pd.DatetimeIndex(df["tday"])
            covered = (td >= cal.min()) & (td <= cal.max())
            df = df[~covered | td.isin(cal)]
    return df


EXCHANGE_PROXY = {"SPX500": "SPY", "NDX100": "QQQ", "DAX40": "^GDAXI"}


@lru_cache(maxsize=8)
def exchange_days(symbol: str) -> pd.DatetimeIndex | None:
    """Trading days of the underlying cash market (from Yahoo daily bars), if available."""
    t = EXCHANGE_PROXY.get(symbol.upper())
    if t is None or not (RAW_DIR / "yahoo_daily.parquet").exists():
        return None
    try:
        d = yahoo_daily(t)
    except Exception:
        return None
    d = d[d["volume"].fillna(0) > 0] if t != "^GDAXI" else d
    return pd.DatetimeIndex(d.index.normalize().unique())


def resample_bars(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    """Left-closed, left-labelled OHLCV resample (label = bar start). Empty bins dropped."""
    if tf in ("1d", "D"):
        raise ValueError("use daily_bars() for session-aware daily bars")
    rule = f"{TF_MINUTES[tf]}min"
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    out = df[list(agg)].resample(rule, label="left", closed="left").agg(agg)
    out = out.dropna(subset=["close"])
    if df["volume"].isna().all():
        out["volume"] = np.nan
    return out


def annotate_sessions(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    inst = get_instrument(symbol)
    local = df.index.tz_convert(inst.session_tz)
    out = df.copy()
    out["local"] = local
    mod = local.hour * 60 + local.minute
    out["minute_of_day"] = mod
    roll_h, roll_m = (int(x) for x in inst.day_roll.split(":"))
    roll = roll_h * 60 + roll_m
    # trading day: bars at/after the roll time belong to the next calendar day
    day = local.normalize().tz_localize(None)
    shift = (mod >= roll) & (roll > 0)
    tday = day + pd.to_timedelta(shift.astype(int), unit="D")
    out["tday"] = tday
    if inst.rth is not None:
        a = _hm(inst.rth[0])
        b = _hm(inst.rth[1])
        out["in_rth"] = (mod >= a) & (mod < b)
    else:
        out["in_rth"] = True
    # FX-style weekend: trading days that fall on Sat/Sun are folded into Monday
    wd = pd.DatetimeIndex(out["tday"]).weekday
    if inst.asset_class != "crypto":
        adj = np.where(wd == 5, 2, np.where(wd == 6, 1, 0))
        out["tday"] = out["tday"] + pd.to_timedelta(adj, unit="D")
    return out


def _hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def daily_bars(symbol: str, rth_only: bool | None = None, start: str | None = None,
               end: str | None = None) -> pd.DataFrame:
    """Session-aware daily OHLC built from 1-minute bars.

    For instruments with RTH (indices) and ``rth_only`` (default True for them)
    the daily bar spans the regular session only, so ``open`` is the cash open.
    """
    inst = get_instrument(symbol)
    if rth_only is None:
        rth_only = inst.rth is not None
    m = load_bars(symbol, "1m", start=start, end=end, rth_only=rth_only)
    m = m.assign(_ts=m.index)
    g = m.groupby("tday", sort=True)
    d = pd.DataFrame({
        "open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
        "close": g["close"].last(), "volume": g["volume"].sum(min_count=1),
        "n_bars": g["close"].size(),
        "first_ts": g["_ts"].first(), "last_ts": g["_ts"].last(),
    })
    d.index.name = "tday"
    return d


def yahoo_daily(ticker: str) -> pd.DataFrame:
    path = RAW_DIR / "yahoo_daily.parquet"
    if not path.exists():
        from .sources import YAHOO_TICKERS, download_yahoo_daily

        download_yahoo_daily(YAHOO_TICKERS)
    df = pd.read_parquet(path)
    df = df[df["ticker"] == ticker].drop(columns="ticker").set_index("date").sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df.dropna(subset=["close"])


def risk_free_daily() -> pd.Series:
    """Annualised USD risk-free proxy (13-week T-bill, ^IRX / 100), daily, ffilled."""
    try:
        irx = yahoo_daily("^IRX")["close"] / 100.0
    except Exception:
        return pd.Series(dtype=float)
    return irx.clip(lower=0).asfreq("D").ffill()


def duck() -> duckdb.DuckDBPyConnection:
    """DuckDB connection with views over every stored Parquet bar file."""
    con = duckdb.connect(str(DUCKDB_PATH))
    for p in BARS_DIR.glob("*_1m.parquet"):
        sym = p.stem.replace("_1m", "")
        con.execute(f"CREATE OR REPLACE VIEW bars_{sym.lower()} AS SELECT * FROM read_parquet('{p.as_posix()}')")
    return con
