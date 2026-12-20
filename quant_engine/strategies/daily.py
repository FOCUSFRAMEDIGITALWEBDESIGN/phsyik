"""Daily-frequency strategies evaluated with a vectorised portfolio backtester.

Timing: weights are decided with information up to the close of day t and earn
the return of day t+1 (or the overnight interval t close -> t+1 open).
Costs: per-unit turnover cost in bps (per side) + optional short financing.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..analytics.timeseries import kalman_hedge_ratio
from ..data.store import yahoo_daily

# Yahoo tickers used as tradable proxies (ETFs where available, to avoid futures roll artefacts)
TSMOM_UNIVERSE = {"SPX500": "SPY", "NDX100": "QQQ", "DAX40": "^GDAXI", "XAUUSD": "GLD", "EURUSD": "EURUSD=X",
                  "GBPUSD": "GBPUSD=X", "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD"}
COST_BPS = {"SPY": 1.3, "QQQ": 1.5, "^GDAXI": 1.5, "GLD": 2.0, "EURUSD=X": 0.8, "GBPUSD=X": 1.0,
            "BTC-USD": 6.5, "ETH-USD": 7.0}


def load_closes(tickers, adjusted: bool = True) -> pd.DataFrame:
    cols = {}
    for t in tickers:
        d = yahoo_daily(t)
        cols[t] = d["adj_close"] if adjusted and "adj_close" in d else d["close"]
    df = pd.DataFrame(cols).sort_index()
    return df


def portfolio_returns(weights: pd.DataFrame, rets: pd.DataFrame, cost_bps: pd.Series,
                      cost_mult: float = 1.0) -> tuple[pd.Series, pd.DataFrame]:
    """weights at t (decided at close t) applied to returns of t+1."""
    w = weights.reindex(rets.index).ffill().fillna(0.0)
    held = w.shift(1).fillna(0.0)
    gross = (held * rets.fillna(0.0)).sum(axis=1)
    turn = (w - w.shift(1).fillna(0.0)).abs()
    cost = (turn * cost_bps.reindex(w.columns).fillna(2.0) * 1e-4 * cost_mult).sum(axis=1).shift(1).fillna(0.0)
    net = gross - cost
    trades = turn.stack()
    trades = trades[trades > 1e-9].reset_index()
    trades.columns = ["date", "asset", "turnover"]
    return net, trades


# =============================================================================== TSMOM
def tsmom(params: dict, start=None, end=None, cost_mult: float = 1.0) -> dict:
    """Time-series momentum (Moskowitz, Ooi & Pedersen 2012), per-asset volatility
    targeting, equal risk budget, rebalanced every ``rebalance`` trading days."""
    lb = params.get("lookback", 252)
    tv = params.get("target_vol", 0.10)
    reb = params.get("rebalance", 21)
    vol_n = params.get("vol_halflife", 60)
    skip = params.get("skip", 0)
    tick = list(TSMOM_UNIVERSE.values())
    px = load_closes(tick)
    # per-asset calculations on each asset's own trading calendar
    rets = px.apply(lambda s: s.dropna().pct_change()).reindex(px.index)
    sig = px.apply(lambda s: np.sign(s.dropna().shift(skip) / s.dropna().shift(lb + skip) - 1)).reindex(px.index).ffill(limit=5)
    vol = px.apply(lambda s: s.dropna().pct_change().ewm(halflife=vol_n, min_periods=40).std()
                   * np.sqrt(365 if s.name in ("BTC-USD", "ETH-USD") else 252)).reindex(px.index).ffill(limit=5)
    w = (sig * (tv / vol)).clip(-params.get("max_w", 2.0), params.get("max_w", 2.0)) / len(tick)
    # rebalance only every `reb` business days
    mask = np.zeros(len(w), bool)
    mask[::reb] = True
    w = w.where(pd.Series(mask, index=w.index), np.nan).ffill()
    if start is not None:
        w, rets = w[w.index >= start], rets[rets.index >= start]
    if end is not None:
        w, rets = w[w.index < end], rets[rets.index < end]
    net, trades = portfolio_returns(w, rets, pd.Series(COST_BPS), cost_mult)
    # only count from the first day with any position (warm-up)
    first = (w.abs().sum(axis=1) > 0).idxmax() if (w.abs().sum(axis=1) > 0).any() else net.index[0]
    return {"returns": net[net.index > first], "trades": trades, "weights": w}


# =============================================================================== overnight drift
def overnight_drift(params: dict, start=None, end=None, cost_mult: float = 1.0) -> dict:
    """Hold an index ETF only overnight (close -> next open), dividend-adjusted.
    ``side='overnight'`` or ``'intraday'`` (open -> close) for comparison."""
    t = params.get("ticker", "SPY")
    d = yahoo_daily(t)
    adj = (d["adj_close"] / d["close"]).fillna(1.0)
    on = (d["open"] * adj) / (d["close"] * adj).shift(1) - 1  # close(t-1) -> open(t)
    intra = d["close"] / d["open"] - 1
    r = on if params.get("side", "overnight") == "overnight" else intra
    cost = 2 * COST_BPS.get(t, 1.5) * 1e-4 * cost_mult  # round trip every day
    # optional filter: only hold overnight if yesterday's intraday return was negative (causal)
    if params.get("filter") == "after_down_day":
        cond = (intra.shift(1) < 0)
        r = r.where(cond, 0.0)
        net = r - cost * cond.astype(float)
    else:
        net = r - cost
    net = net.dropna()
    if start is not None:
        net = net[net.index >= start]
    if end is not None:
        net = net[net.index < end]
    tr = pd.DataFrame({"date": net.index, "ret": net.to_numpy()})
    return {"returns": net, "trades": tr}


# =============================================================================== pairs / cointegration
PAIRS = {"SPY_QQQ": ("SPY", "QQQ"), "BTC_ETH": ("BTC-USD", "ETH-USD"), "EUR_GBP": ("EURUSD=X", "GBPUSD=X"),
         "GLD_SPY": ("GLD", "SPY")}


def pairs_trading(params: dict, start=None, end=None, cost_mult: float = 1.0) -> dict:
    """Cointegration pairs trading.

    Hedge ratio: rolling OLS over ``formation`` days (Engle-Granger) or a Kalman
    filter (``hedge='kalman'``). Trade only while the trailing Engle-Granger test
    p-value < ``coint_p`` (re-estimated every 21 days, strictly past data).
    z-score of the spread: enter at |z| > entry_z, exit at |z| < exit_z, stop at
    |z| > stop_z. Legs are dollar-neutral-ish via the hedge ratio on log prices.
    """
    from statsmodels.tsa.stattools import coint

    a, b = PAIRS[params.get("pair", "SPY_QQQ")]
    px = load_closes([a, b]).dropna()
    la, lb = np.log(px[a]), np.log(px[b])
    F = params.get("formation", 252)
    ez, xz, sz = params.get("entry_z", 2.0), params.get("exit_z", 0.5), params.get("stop_z", 4.0)
    zwin = params.get("z_window", 60)
    if params.get("hedge", "ols") == "kalman":
        kf = kalman_hedge_ratio(la.to_numpy(), lb.to_numpy(), delta=params.get("delta", 1e-4), r=1e-3)
        beta = pd.Series(kf["beta"].to_numpy(), index=px.index)
        alpha = pd.Series(kf["alpha"].to_numpy(), index=px.index)
    else:
        cov = la.rolling(F).cov(lb)
        var = lb.rolling(F).var()
        beta = (cov / var)
        alpha = la.rolling(F).mean() - beta * lb.rolling(F).mean()
    spread = la - (alpha + beta * lb)
    z = (spread - spread.rolling(zwin).mean()) / spread.rolling(zwin).std()
    # cointegration gate, re-tested every 21 days on the trailing window
    gate = pd.Series(np.nan, index=px.index)
    for i in range(F, len(px), 21):
        try:
            p = coint(la.iloc[i - F:i], lb.iloc[i - F:i])[1]
        except Exception:
            p = 1.0
        gate.iloc[i] = p
    gate = gate.ffill()
    ok = gate < params.get("coint_p", 0.10)
    pos = np.zeros(len(px))
    cur = 0
    zz = z.to_numpy()
    okk = ok.to_numpy()
    for i in range(len(px)):
        if not np.isfinite(zz[i]):
            pos[i] = 0
            cur = 0
            continue
        if cur == 0:
            if okk[i] and zz[i] > ez:
                cur = -1
            elif okk[i] and zz[i] < -ez:
                cur = 1
        else:
            if abs(zz[i]) < xz or abs(zz[i]) > sz:
                cur = 0
        pos[i] = cur
    pos = pd.Series(pos, index=px.index)
    bb = beta.clip(-5, 5).fillna(0)
    # weights: long 1 unit of A vs short beta units of B (log-price hedge), scaled to gross 1
    gross = 1 + bb.abs()
    wA = pos / gross
    wB = -pos * bb / gross
    W = pd.DataFrame({a: wA, b: wB})
    rets = px.pct_change()
    if start is not None:
        W, rets = W[W.index >= start], rets[rets.index >= start]
    if end is not None:
        W, rets = W[W.index < end], rets[rets.index < end]
    net, trades = portfolio_returns(W, rets, pd.Series(COST_BPS), cost_mult)
    return {"returns": net.iloc[F:] if start is None else net, "trades": trades, "z": z, "gate": gate}


DAILY_REGISTRY = {"tsmom": tsmom, "overnight_drift": overnight_drift, "pairs_trading": pairs_trading}
