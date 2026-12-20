"""Data-quality controls for the 1-minute sources.

1. ``KNOWN_BAD_PERIODS``: periods in which a source file demonstrably contains a
   different instrument or unusable data. They are removed in ``store.load_bars``
   for every consumer (research, backtests, API). Each entry documents the evidence.
2. ``reference_check``: compares the daily close built from the 1-minute data with
   an independent Yahoo Finance reference series and flags days with a level
   mismatch. It is the check that found the DAX problem (RESEARCH_LOG 009) and
   should be rerun whenever data is re-downloaded (``python -m quant_engine quality``).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ..config import RESULTS_DIR

# Independent daily reference for each instrument (same underlying, Yahoo Finance)
REFERENCE = {"SPX500": "^GSPC", "NDX100": "^NDX", "DAX40": "^GDAXI", "XAUUSD": "GC=F",
             "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD"}

# [start, end) in UTC
KNOWN_BAD_PERIODS: dict[str, list[dict]] = {
    "DAX40": [{
        "start": "2020-06-14 22:00", "end": "2023-12-03 23:00",
        "reason": "HistData GRXEUR file holds a different index in this period: level 3,000-4,400 instead of "
                  "11,000-16,000 (consistent with Euro Stoxx 50), jump of -133% log return on 2020-06-15 and "
                  "+131% on 2023-12-04. 637,707 one-minute bars removed (RESEARCH_LOG 009).",
    }],
}


def drop_bad_periods(df: pd.DataFrame, symbol: str, ts_col: str = "ts") -> pd.DataFrame:
    periods = KNOWN_BAD_PERIODS.get(symbol.upper())
    if not periods:
        return df
    ts = df[ts_col] if ts_col in df else df.index.to_series()
    keep = np.ones(len(df), bool)
    for p in periods:
        a, b = pd.Timestamp(p["start"], tz="UTC"), pd.Timestamp(p["end"], tz="UTC")
        keep &= ~((ts >= a) & (ts < b)).to_numpy()
    return df[keep]


def reference_check(symbol: str, tol: float = 0.10) -> dict:
    """Daily close (1-minute source) vs. the Yahoo reference close of the same date.

    A day is flagged if |log(source / reference)| > log(1 + tol). The tolerance is
    wide on purpose: CFD vs. cash index, spot vs. front-month gold future and
    different closing times legitimately differ by up to a few percent; a different
    instrument or a scaling error does not.
    """
    from .store import daily_bars, yahoo_daily

    d = daily_bars(symbol)
    ref = yahoo_daily(REFERENCE[symbol])["close"]
    ref.index = pd.DatetimeIndex(ref.index).normalize()
    src = d["close"].copy()
    src.index = pd.DatetimeIndex(src.index).tz_localize(None).normalize()
    j = pd.concat([src.rename("src"), ref.rename("ref")], axis=1, sort=True).dropna()
    lr = np.log(j["src"] / j["ref"])
    bad = lr.abs() > np.log1p(tol)
    runs = []
    if bad.any():
        idx = j.index[bad]
        start = prev = idx[0]
        for t in idx[1:]:
            if (t - prev).days > 7:
                runs.append((start, prev))
                start = t
            prev = t
        runs.append((start, prev))
    return {"symbol": symbol, "reference": REFERENCE[symbol], "n_days_compared": int(len(j)),
            "median_abs_log_diff": float(lr.abs().median()), "p99_abs_log_diff": float(lr.abs().quantile(0.99)),
            "max_abs_log_diff": float(lr.abs().max()), "n_flagged_days": int(bad.sum()),
            "flagged_runs": [{"start": str(a.date()), "end": str(b.date())} for a, b in runs],
            "tolerance": tol, "known_bad_periods": KNOWN_BAD_PERIODS.get(symbol, [])}


def run_quality_report(symbols=None) -> dict:
    from .instruments import INSTRUMENTS

    out = {}
    for s in symbols or list(INSTRUMENTS):
        try:
            out[s] = reference_check(s)
        except Exception as exc:  # reference missing etc.
            out[s] = {"symbol": s, "error": str(exc)}
    (RESULTS_DIR / "data_quality.json").write_text(json.dumps(out, indent=1, default=str))
    return out
