"""Raw data acquisition and normalisation.

Sources (all reachable from the research environment, all free):

* HistData.com 1-minute bars, mirrored as Parquet on Hugging Face
  (dataset ``elthariel/histdata_fx_1m``): SPXUSD, NSXUSD, GRXEUR, XAUUSD,
  EURUSD, GBPUSD.
* Binance BTC/USDT and ETH/USDT 1-minute klines mirrored on Hugging Face
  (``humblefool06/btc-usdt-1m-candles``, ``humblefool06/eth-usdt-1m-candles``).
* Yahoo Finance daily bars (via ``yfinance``) for long-horizon daily studies,
  VIX and the 13-week T-bill yield (financing-cost model).

Timestamp finding (documented in RESEARCH_LOG.md, entry 001): the HF HistData
export claims UTC, but intraday volatility spikes (08:30 New York macro
releases, 09:30 NYSE open, 16:00 NYSE close, 09:00 Xetra open) show that the
stored timestamps equal *New York wall-clock time + 5 h*. They are therefore
converted with ``ts - 5h -> localize(America/New_York) -> UTC``. The test
``tests/test_data.py::test_histdata_timezone_fix`` re-verifies this on data.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from ..config import BARS_DIR, RAW_DIR
from .instruments import INSTRUMENTS, Instrument

log = logging.getLogger(__name__)

HF_HISTDATA = "https://huggingface.co/datasets/elthariel/histdata_fx_1m/resolve/main/{sym}/{kind}.parquet"
HF_CRYPTO = "https://huggingface.co/datasets/{repo}/resolve/main/data/{file}"
CRYPTO_FILES = {
    "BTCUSD": ("humblefool06/btc-usdt-1m-candles", "btc_usdt_1m.jsonl"),
    "ETHUSD": ("humblefool06/eth-usdt-1m-candles", "eth_usdt_1m.jsonl"),
}
BAR_COLUMNS = ["ts", "open", "high", "low", "close", "volume"]


def _download(url: str, dest: Path, timeout: int = 900, retries: int = 4) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(retries):
        try:
            with requests.get(url, stream=True, timeout=timeout) as r:
                r.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        fh.write(chunk)
            tmp.rename(dest)
            return dest
        except Exception as exc:  # network errors -> backoff
            wait = 2 ** (attempt + 1)
            log.warning("download %s failed (%s); retry in %ss", url, exc, wait)
            time.sleep(wait)
    raise RuntimeError(f"Could not download {url}")


# --------------------------------------------------------------------------- HistData
# Empirically determined reference clock of each HF-HistData file (see RESEARCH_LOG 001):
#   stored_ts = wall_clock(tz) + offset
HISTDATA_CLOCK = {
    "grxeur": ("Europe/Berlin", -1),  # follows European DST
}
HISTDATA_DEFAULT_CLOCK = ("America/New_York", 5)  # follows US DST


def histdata_fix_timestamps(ts: pd.Series, sym: str = "") -> pd.Series:
    """Convert HF-HistData timestamps (labelled UTC, actually a DST-following wall clock
    plus a fixed offset) to true UTC.

    Ambiguous / non-existent local times around DST switches (weekend nights, when
    these markets are closed) become NaT and are dropped by the caller.
    """
    tz, offset_h = HISTDATA_CLOCK.get(sym, HISTDATA_DEFAULT_CLOCK)
    naive = ts.dt.tz_localize(None) if ts.dt.tz is not None else ts
    wall = naive - pd.Timedelta(hours=offset_h)
    local = wall.dt.tz_localize(tz, ambiguous="NaT", nonexistent="NaT")
    return local.dt.tz_convert("UTC")


def load_histdata_raw(sym: str) -> pd.DataFrame:
    path = _download(HF_HISTDATA.format(sym=sym, kind="ticks"), RAW_DIR / "histdata" / f"{sym}.parquet")
    df = pd.read_parquet(path)
    df["ts"] = histdata_fix_timestamps(df["ts"], sym)
    df = df.dropna(subset=["ts"])
    df["volume"] = np.nan  # HistData volume column is identically zero -> unknown
    return df[BAR_COLUMNS]


# --------------------------------------------------------------------------- crypto
def load_crypto_raw(symbol: str) -> pd.DataFrame:
    pq = RAW_DIR / "crypto" / f"{symbol.lower()[:3]}usdt.parquet"
    if not pq.exists():
        repo, file = CRYPTO_FILES[symbol]
        jsonl = _download(HF_CRYPTO.format(repo=repo, file=file), RAW_DIR / "crypto" / file)
        df = pd.read_json(jsonl, lines=True)
        df["ts"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df[BAR_COLUMNS].to_parquet(pq, index=False)
        jsonl.unlink(missing_ok=True)
    df = pd.read_parquet(pq)
    return df[BAR_COLUMNS]


# --------------------------------------------------------------------------- cleaning
def clean_bars(df: pd.DataFrame, spike_filter: bool = True) -> tuple[pd.DataFrame, dict]:
    """Basic cleaning. Returns cleaned frame and a quality report.

    The spike filter is meant for *quote* streams (HistData). Exchange trade
    klines (crypto) are real transactions and are not altered.
    """
    rep: dict = {"rows_in": int(len(df))}
    df = df.sort_values("ts").drop_duplicates("ts", keep="last").reset_index(drop=True)
    rep["duplicates_removed"] = rep["rows_in"] - int(len(df))
    for c in ("open", "high", "low", "close"):
        df[c] = df[c].astype("float64")
    bad = (df[["open", "high", "low", "close"]] <= 0).any(axis=1) | df[["open", "high", "low", "close"]].isna().any(axis=1)
    rep["nonpositive_or_nan_removed"] = int(bad.sum())
    df = df[~bad].copy()
    # enforce OHLC consistency (some vendors deliver high < close etc.)
    hi = df[["open", "high", "low", "close"]].max(axis=1)
    lo = df[["open", "high", "low", "close"]].min(axis=1)
    rep["ohlc_inconsistent_fixed"] = int(((df["high"] != hi) | (df["low"] != lo)).sum())
    df["high"], df["low"] = hi, lo
    # spike filter: a bar whose range is > 25 robust sigmas of 1-min log returns AND
    # which fully reverts on the next bar is a bad tick (flagged, prices clipped to neighbours)
    lr = np.log(df["close"]).diff()
    mad = (lr - lr.median()).abs().rolling(10_000, min_periods=500).median() * 1.4826
    z = (lr / mad).abs()
    revert = (lr * lr.shift(-1) < 0) & (lr.shift(-1).abs() > 0.8 * lr.abs())
    spikes = (z > 25) & revert & spike_filter
    rep["spikes_flagged"] = int(spikes.sum())
    if spikes.any():
        prev_close = df["close"].shift(1)
        df.loc[spikes, ["open", "high", "low", "close"]] = np.column_stack([prev_close[spikes]] * 4)
    rep["rows_out"] = int(len(df))
    rep["start"] = str(df["ts"].min())
    rep["end"] = str(df["ts"].max())
    return df.reset_index(drop=True), rep


def build_bars(symbol: str, force: bool = False) -> Path:
    """Download (if needed), normalise and store canonical 1-minute bars."""
    inst: Instrument = INSTRUMENTS[symbol]
    out = BARS_DIR / f"{symbol}_1m.parquet"
    if out.exists() and not force:
        return out
    kind, ref = inst.source.split(":", 1)
    if kind == "histdata":
        raw = load_histdata_raw(ref)
    elif kind == "hf":
        raw = load_crypto_raw(symbol)
    else:  # pragma: no cover
        raise ValueError(inst.source)
    df, rep = clean_bars(raw, spike_filter=(kind == "histdata"))
    df.to_parquet(out, index=False)
    rep["symbol"] = symbol
    pd.Series(rep).to_json(BARS_DIR / f"{symbol}_1m.quality.json", indent=2)
    log.info("built %s: %s", symbol, rep)
    return out


# --------------------------------------------------------------------------- Yahoo daily
def download_yahoo_daily(tickers: list[str], start: str = "2000-01-01", force: bool = False) -> Path:
    """Daily OHLCV (unadjusted + adjusted close) from Yahoo Finance."""
    out = RAW_DIR / "yahoo_daily.parquet"
    if out.exists() and not force:
        return out
    import yfinance as yf

    frames = []
    for t in tickers:
        for attempt in range(4):
            try:
                d = yf.download(t, start=start, interval="1d", auto_adjust=False, progress=False,
                                threads=False, multi_level_index=False)
                break
            except Exception as exc:  # pragma: no cover - network
                log.warning("yahoo %s failed: %s", t, exc)
                time.sleep(2 ** (attempt + 1))
        else:  # pragma: no cover
            continue
        if d is None or d.empty:
            continue
        d = d.rename(columns=str.lower).rename(columns={"adj close": "adj_close"})
        d.index.name = "date"
        d = d.reset_index()
        d["ticker"] = t
        frames.append(d[["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"]])
    if not frames:
        raise RuntimeError("Yahoo download returned no data")
    pd.concat(frames, ignore_index=True).to_parquet(out, index=False)
    return out


YAHOO_TICKERS = ["SPY", "QQQ", "^GSPC", "^NDX", "^GDAXI", "GC=F", "EURUSD=X", "GBPUSD=X",
                 "BTC-USD", "ETH-USD", "^VIX", "^IRX", "TLT", "GLD"]


def download_all(force: bool = False) -> dict:
    report = {}
    for sym in INSTRUMENTS:
        report[sym] = str(build_bars(sym, force=force))
    try:
        report["yahoo"] = str(download_yahoo_daily(YAHOO_TICKERS, force=force))
    except Exception as exc:  # pragma: no cover - network
        report["yahoo"] = f"FAILED: {exc}"
    return report
