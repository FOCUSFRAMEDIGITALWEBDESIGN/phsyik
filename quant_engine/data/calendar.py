"""Trading sessions and intraday event windows (all defined in local exchange/market time).

Event schedules that are rule-based (and therefore reproducible without an
external calendar feed) are generated here. Irregular events (FOMC meetings,
CPI dates) are loaded from ``data/events/*.csv`` if present; the system never
fabricates such dates. See quant_engine.data.events.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Local-time session windows used by seasonality / event studies
SESSIONS = {
    "asia": ("Asia/Tokyo", "09:00", "15:00"),
    "london": ("Europe/London", "08:00", "16:30"),
    "newyork": ("America/New_York", "09:30", "16:00"),
    "xetra": ("Europe/Berlin", "09:00", "17:30"),
}

# Intraday anchors (local time). LBMA gold price auctions 10:30 & 15:00 London;
# WM/Refinitiv FX benchmark ("London 4pm fix") 16:00 London.
ANCHORS = {
    "london_open": ("Europe/London", "08:00"),
    "ny_open": ("America/New_York", "09:30"),
    "ny_close": ("America/New_York", "16:00"),
    "xetra_open": ("Europe/Berlin", "09:00"),
    "gold_am_fix": ("Europe/London", "10:30"),
    "gold_pm_fix": ("Europe/London", "15:00"),
    "wmr_fx_fix": ("Europe/London", "16:00"),
    "us_macro_0830": ("America/New_York", "08:30"),
    "us_macro_1000": ("America/New_York", "10:00"),
    "fomc_1400": ("America/New_York", "14:00"),
}


def local_minutes(index: pd.DatetimeIndex, tz: str) -> np.ndarray:
    loc = index.tz_convert(tz)
    return np.asarray(loc.hour * 60 + loc.minute)


def in_session(index: pd.DatetimeIndex, session: str) -> np.ndarray:
    tz, a, b = SESSIONS[session]
    m = local_minutes(index, tz)
    ha, ma = map(int, a.split(":"))
    hb, mb = map(int, b.split(":"))
    return (m >= ha * 60 + ma) & (m < hb * 60 + mb)


def session_label(index: pd.DatetimeIndex) -> np.ndarray:
    """Dominant session label per bar (overlaps resolved: newyork > london > asia)."""
    lab = np.full(len(index), "off", dtype=object)
    for s in ("asia", "london", "newyork"):
        lab[in_session(index, s)] = s
    lon = in_session(index, "london")
    ny = in_session(index, "newyork")
    lab[lon & ny] = "ldn_ny_overlap"
    return lab


def anchor_mask(index: pd.DatetimeIndex, anchor: str) -> np.ndarray:
    tz, hm = ANCHORS[anchor]
    h, m = map(int, hm.split(":"))
    return local_minutes(index, tz) == h * 60 + m


def first_friday_nfp_dates(start: str, end: str) -> pd.DatetimeIndex:
    """US Employment Situation release *approximation*: first Friday of each month.

    The BLS schedule deviates from this rule in some months (e.g. when the first
    Friday is very early or a holiday). It is used only as a clearly labelled
    proxy ("nfp_rule") and never presented as the official calendar.
    """
    months = pd.date_range(start, end, freq="MS")
    out = []
    for m in months:
        d = m + pd.offsets.Week(weekday=4) if m.weekday() != 4 else m
        out.append(d)
    return pd.DatetimeIndex(out)
