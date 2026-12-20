"""Performance and risk metrics (net of all modelled costs)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats


def _clean(r: pd.Series) -> np.ndarray:
    x = np.asarray(pd.Series(r).dropna(), float)
    return x[np.isfinite(x)]


def sharpe(r, periods: int = 252, rf: float = 0.0) -> float:
    x = _clean(r) - rf / periods
    if len(x) < 2 or x.std(ddof=1) == 0:
        return 0.0
    return float(x.mean() / x.std(ddof=1) * math.sqrt(periods))


def sortino(r, periods: int = 252) -> float:
    x = _clean(r)
    if len(x) < 2:
        return 0.0
    dd = np.sqrt(np.mean(np.minimum(x, 0) ** 2))
    return float(x.mean() / dd * math.sqrt(periods)) if dd > 0 else 0.0


def equity_from_returns(r) -> np.ndarray:
    return np.cumprod(1 + _clean(r))


def drawdown_series(equity: np.ndarray) -> np.ndarray:
    peak = np.maximum.accumulate(equity)
    return equity / peak - 1.0


def max_drawdown(r) -> float:
    eq = equity_from_returns(r)
    if len(eq) == 0:
        return 0.0
    eq = np.concatenate([[1.0], eq])
    return float(drawdown_series(eq).min())


def max_drawdown_duration(r) -> int:
    eq = np.concatenate([[1.0], equity_from_returns(r)])
    peak = np.maximum.accumulate(eq)
    under = eq < peak
    longest = cur = 0
    for u in under:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    return int(longest)


def rows_per_year(index, default: int = 252) -> int:
    """Observed number of return rows per calendar year (e.g. ~365 when weekends are included).
    Used to annualise series whose calendar mixes markets (crypto trades on weekends)."""
    idx = pd.DatetimeIndex(index)
    if len(idx) < 30:
        return default
    years = (idx.max() - idx.min()).days / 365.25
    return int(round(len(idx) / years)) if years >= 0.5 else default


def cagr(r, periods: int = 252) -> float:
    x = _clean(r)
    if len(x) == 0:
        return 0.0
    total = np.prod(1 + x)
    years = len(x) / periods
    if total <= 0:
        return -1.0
    return float(total ** (1 / years) - 1) if years > 0 else 0.0


def var_es(r, alpha: float = 0.05) -> tuple[float, float]:
    """Historical VaR and Expected Shortfall (as negative returns)."""
    x = _clean(r)
    if len(x) == 0:
        return 0.0, 0.0
    q = np.quantile(x, alpha)
    tail = x[x <= q]
    return float(q), float(tail.mean() if len(tail) else q)


def streaks(pnl: np.ndarray) -> tuple[int, int]:
    """Longest run of losing and winning trades."""
    max_l = max_w = cl = cw = 0
    for p in pnl:
        if p < 0:
            cl += 1
            cw = 0
        elif p > 0:
            cw += 1
            cl = 0
        else:
            cl = cw = 0
        max_l, max_w = max(max_l, cl), max(max_w, cw)
    return max_l, max_w


def equity_stability(r) -> dict:
    """R^2 of a linear fit to log equity and the K-ratio (slope / se(slope) / sqrt(n))."""
    eq = equity_from_returns(r)
    if len(eq) < 10:
        return {"r2": 0.0, "k_ratio": 0.0}
    y = np.log(eq)
    t = np.arange(len(y))
    res = stats.linregress(t, y)
    k = res.slope / res.stderr / math.sqrt(len(y)) if res.stderr > 0 else 0.0
    return {"r2": float(res.rvalue ** 2) * (1 if res.slope > 0 else -1), "k_ratio": float(k)}


def probabilistic_sharpe(r, sr_benchmark: float = 0.0) -> float:
    """PSR (Bailey & Lopez de Prado 2012): P(true SR > benchmark) using non-annualised SR,
    adjusting for skewness and kurtosis."""
    x = _clean(r)
    n = len(x)
    if n < 10 or x.std(ddof=1) == 0:
        return 0.5
    sr = x.mean() / x.std(ddof=1)
    g3 = stats.skew(x)
    g4 = stats.kurtosis(x, fisher=False)
    denom = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    z = (sr - sr_benchmark) * math.sqrt(n - 1) / denom
    return float(stats.norm.cdf(z))


def newey_west_tstat(r, lags: int | None = None) -> float:
    x = _clean(r)
    n = len(x)
    if n < 10:
        return 0.0
    if lags is None:
        lags = int(4 * (n / 100) ** (2 / 9))
    e = x - x.mean()
    s = e @ e / n
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        s += 2 * w * (e[L:] @ e[:-L]) / n
    se = math.sqrt(max(s, 1e-300) / n)
    return float(x.mean() / se)


def risk_of_ruin_analytic(win_rate: float, payoff: float, risk_frac: float, ruin_frac: float = 0.5) -> float:
    """Approximate probability of losing ``ruin_frac`` of capital when each trade risks
    ``risk_frac`` of equity (fixed fractional), win probability p and payoff ratio b.
    Uses the classic gambler's-ruin approximation with edge per unit risk."""
    p, b = win_rate, payoff
    edge = p * b - (1 - p)
    if edge <= 0:
        return 1.0
    var = p * b ** 2 + (1 - p) - edge ** 2
    if var <= 0 or risk_frac <= 0:
        return 0.0
    units = -math.log(1 - ruin_frac) / risk_frac  # log-capital units to ruin
    return float(min(1.0, math.exp(-2 * edge * units / var)))


def trade_stats(trades: pd.DataFrame, ret_col: str = "ret_notional") -> dict:
    if trades is None or len(trades) == 0:
        return {"n_trades": 0}
    pnl = trades["pnl"].to_numpy(float)
    r = trades[ret_col].to_numpy(float)
    wins = r[r > 0]
    losses = r[r < 0]
    gp = pnl[pnl > 0].sum()
    gl = pnl[pnl < 0].sum()
    p = len(wins) / len(r)
    avg_w = wins.mean() if len(wins) else 0.0
    avg_l = -losses.mean() if len(losses) else 0.0
    ml, mw = streaks(pnl)
    costs = (trades["commission"].sum() + trades.get("financing", pd.Series(0)).sum())
    out = {
        "n_trades": int(len(r)),
        "win_rate": float(p),
        "avg_win": float(avg_w),
        "avg_loss": float(avg_l),
        "payoff_ratio": float(avg_w / avg_l) if avg_l > 0 else float("inf"),
        "profit_factor": float(gp / abs(gl)) if gl < 0 else float("inf"),
        # Expected value per trade (net, unlevered return on notional):
        # EV = p*avgW - q*avgL  (costs already deducted from each trade)
        "expected_value": float(p * avg_w - (1 - p) * avg_l),
        "mean_trade_ret": float(r.mean()),
        "median_trade_ret": float(np.median(r)),
        "trade_ret_tstat": float(r.mean() / (r.std(ddof=1) / math.sqrt(len(r)))) if len(r) > 2 and r.std(ddof=1) > 0 else 0.0,
        "max_consec_losses": int(ml),
        "max_consec_wins": int(mw),
        "avg_bars_held": float(trades["bars_held"].mean()),
        "commission_total": float(trades["commission"].sum()),
        "costs_total": float(costs),
        "long_share": float((trades["side"] > 0).mean()),
        "skew_trade": float(stats.skew(r)) if len(r) > 3 else 0.0,
        "top5pct_pnl_share": float(np.sort(pnl)[::-1][: max(1, len(pnl) // 20)].sum() / pnl.sum()) if pnl.sum() != 0 else float("nan"),
    }
    if "mfe" in trades:
        out["avg_mfe"] = float(trades["mfe"].mean())
        out["avg_mae"] = float(trades["mae"].mean())
    return out


def summarize(daily_ret: pd.Series, trades: pd.DataFrame | None = None, periods: int = 252,
              exposure: pd.Series | None = None) -> dict:
    r = pd.Series(daily_ret).dropna()
    v, es = var_es(r, 0.05)
    v1, es1 = var_es(r, 0.01)
    mdd = max_drawdown(r)
    total = float(np.prod(1 + r) - 1) if len(r) else 0.0
    c = cagr(r, periods)
    stab = equity_stability(r)
    out = {
        "start": str(r.index.min().date()) if len(r) else None,
        "end": str(r.index.max().date()) if len(r) else None,
        "n_days": int(len(r)),
        "total_return": total,
        "cagr": c,
        "ann_vol": float(r.std(ddof=1) * math.sqrt(periods)) if len(r) > 1 else 0.0,
        "sharpe": sharpe(r, periods),
        "sortino": sortino(r, periods),
        "calmar": float(c / abs(mdd)) if mdd < 0 else 0.0,
        "max_drawdown": mdd,
        "max_dd_duration_days": max_drawdown_duration(r),
        "recovery_factor": float(total / abs(mdd)) if mdd < 0 else 0.0,
        "var_95": v, "es_95": es, "var_99": v1, "es_99": es1,
        "skew": float(stats.skew(r)) if len(r) > 3 else 0.0,
        "kurtosis": float(stats.kurtosis(r)) if len(r) > 3 else 0.0,
        "psr_0": probabilistic_sharpe(r, 0.0),
        "tstat_nw": newey_west_tstat(r),
        "equity_r2": stab["r2"],
        "k_ratio": stab["k_ratio"],
        "pct_days_active": float((r != 0).mean()) if len(r) else 0.0,
    }
    if exposure is not None and len(exposure):
        out["avg_exposure"] = float(pd.Series(exposure).mean())
    if trades is not None:
        out.update(trade_stats(trades))
    return out


def yearly_table(daily_ret: pd.Series, periods: int = 252) -> pd.DataFrame:
    r = pd.Series(daily_ret).dropna()
    g = r.groupby(r.index.year)
    return pd.DataFrame({
        "return": g.apply(lambda x: float(np.prod(1 + x) - 1)),
        "sharpe": g.apply(lambda x: sharpe(x, periods)),
        "max_dd": g.apply(lambda x: max_drawdown(x)),
        "days": g.size(),
    })
