"""Macro event data.

Real calendars are loaded from CSV files in ``data/events/`` with columns
``ts_utc,event,importance`` (e.g. exported from an economic calendar). The repo
ships no hard-coded FOMC/CPI dates: inventing them would contaminate research.

When no calendar is present, a *data-driven* event detector is available:
"news-like" bars are identified as abnormal absolute returns relative to the
same minute-of-day volatility profile (computed causally from the past only).
This captures scheduled releases (08:30/10:00 NY, 14:00 FOMC) and unscheduled
shocks alike and is labelled as such.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..config import DATA_DIR

EVENTS_DIR = DATA_DIR / "events"


def load_calendar() -> pd.DataFrame:
    files = sorted(Path(EVENTS_DIR).glob("*.csv")) if EVENTS_DIR.exists() else []
    if not files:
        return pd.DataFrame(columns=["ts_utc", "event", "importance"])
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True)
    return df.sort_values("ts_utc").reset_index(drop=True)


def shock_bars(bars: pd.DataFrame, lookback_days: int = 60, z: float = 6.0) -> pd.Series:
    """Causal abnormal-move detector.

    For each bar, |log return| is compared with the median absolute return of the
    same local minute-of-day over the previous ``lookback_days`` sessions
    (strictly past data). Returns a boolean Series.
    """
    r = np.log(bars["close"]).diff().abs()
    key = bars["minute_of_day"]
    df = pd.DataFrame({"r": r, "key": key, "tday": bars["tday"]})
    # per minute-of-day rolling median over past sessions, shifted by one session
    base = df.groupby("key")["r"].transform(
        lambda s: s.shift(1).rolling(lookback_days, min_periods=20).median())
    scale = base * 1.4826
    return (df["r"] > z * scale.replace(0, np.nan)).fillna(False)
