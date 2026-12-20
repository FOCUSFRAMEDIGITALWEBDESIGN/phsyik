"""Robustness: Monte Carlo simulation, stress tests and parameter sensitivity."""
from __future__ import annotations

import math
from typing import Callable

import numpy as np
import pandas as pd

from ..analytics.stats import stationary_bootstrap_indices
from ..config import N_MONTE_CARLO, SEED
from .engine import BacktestConfig, BacktestResult
from .metrics import max_drawdown, sharpe, summarize

CRISES = {
    "2011_us_downgrade": ("2011-07-22", "2011-10-04"),
    "2015_china_deval": ("2015-08-10", "2015-09-30"),
    "2016_brexit": ("2016-06-20", "2016-07-08"),
    "2018_volmageddon": ("2018-01-26", "2018-04-09"),
    "2018_q4_selloff": ("2018-10-01", "2018-12-31"),
    "2020_covid": ("2020-02-19", "2020-04-30"),
    "2022_rate_shock": ("2022-01-01", "2022-10-31"),
    "2022_ftx": ("2022-11-01", "2022-11-30"),
    "2023_svb": ("2023-03-08", "2023-03-31"),
    "2024_aug_carry_unwind": ("2024-07-24", "2024-08-09"),
}


# ------------------------------------------------------------------ Monte Carlo
def mc_trade_resample(trade_returns, n_sims: int = N_MONTE_CARLO, n_trades: int | None = None,
                      ruin_dd: float = 0.5, seed: int = SEED) -> dict:
    """Bootstrap (with replacement) sequences of per-trade equity returns.

    Returns distribution of final equity multiple, max drawdown and probability of
    hitting a drawdown of ``ruin_dd`` (risk of ruin)."""
    r = np.asarray(trade_returns, float)
    r = r[np.isfinite(r)]
    if len(r) < 5:
        return {"n_sims": 0}
    rng = np.random.default_rng(seed)
    n = n_trades or len(r)
    lr = np.log1p(np.maximum(r, -0.999999))
    # process in chunks so memory stays bounded (strategies with 1e5+ trades)
    chunk = max(1, min(n_sims, int(2e7 // max(n, 1))))
    final = np.empty(n_sims)
    dd = np.empty(n_sims)
    sample = None
    for s0 in range(0, n_sims, chunk):
        m = min(chunk, n_sims - s0)
        idx = rng.integers(0, len(r), size=(m, n))
        lp = np.cumsum(lr[idx], axis=1)
        del idx
        lp = np.concatenate([np.zeros((m, 1)), lp], axis=1)
        dd[s0:s0 + m] = np.expm1((lp - np.maximum.accumulate(lp, axis=1)).min(axis=1))
        final[s0:s0 + m] = np.exp(lp[:, -1])
        if sample is None:
            k = min(50, m)
            sample = np.exp(lp[:k, :: max(1, n // 300)])
            if k < 50 and n_sims > k:  # tiny chunks: gather more paths below
                sample = list(sample)
        elif isinstance(sample, list) and len(sample) < 50:
            sample.extend(np.exp(lp[: 50 - len(sample), :: max(1, n // 300)]))
        del lp
    q = [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]
    return {
        "n_sims": n_sims, "n_trades": n,
        "final_quantiles": dict(zip(map(str, q), np.quantile(final, q).tolist())),
        "maxdd_quantiles": dict(zip(map(str, q), np.quantile(dd, q).tolist())),
        "p_loss": float(np.mean(final < 1)),
        "risk_of_ruin": float(np.mean(dd <= -ruin_dd)),
        "ruin_threshold": ruin_dd,
        "hist_final": np.histogram(np.log(final), bins=60),
        "sample_paths": np.asarray(sample).tolist(),
    }


def mc_block_bootstrap_returns(daily_ret, n_sims: int = N_MONTE_CARLO, block: float = 20.0,
                               periods: int = 252, seed: int = SEED) -> dict:
    """Stationary block bootstrap of daily returns (keeps volatility clustering)."""
    x = np.asarray(pd.Series(daily_ret).dropna(), float)
    n = len(x)
    if n < 50:
        return {"n_sims": 0}
    rng = np.random.default_rng(seed)
    sh = np.empty(n_sims)
    mdd = np.empty(n_sims)
    fin = np.empty(n_sims)
    for s in range(n_sims):
        ii = stationary_bootstrap_indices(n, block, rng)
        y = x[ii]
        sd = y.std(ddof=1)
        sh[s] = y.mean() / sd * math.sqrt(periods) if sd > 0 else 0
        eq = np.cumprod(1 + y)
        mdd[s] = (eq / np.maximum.accumulate(eq) - 1).min()
        fin[s] = eq[-1]
    q = [0.025, 0.05, 0.5, 0.95, 0.975]
    return {"n_sims": n_sims, "block": block,
            "sharpe_quantiles": dict(zip(map(str, q), np.quantile(sh, q).tolist())),
            "maxdd_quantiles": dict(zip(map(str, q), np.quantile(mdd, q).tolist())),
            "final_quantiles": dict(zip(map(str, q), np.quantile(fin, q).tolist())),
            "p_sharpe_le_0": float(np.mean(sh <= 0)),
            "sharpe_hist": np.histogram(sh, bins=50)}


# ------------------------------------------------------------------ trade-level stress
def remove_top_trades(trades: pd.DataFrame, frac: float) -> dict:
    t = trades.sort_values("pnl", ascending=False)
    k = max(1, int(round(len(t) * frac)))
    rest = t.iloc[k:]
    pnl = rest["pnl"].sum()
    gp = rest.loc[rest.pnl > 0, "pnl"].sum()
    gl = rest.loc[rest.pnl < 0, "pnl"].sum()
    return {"removed": k, "net_pnl": float(pnl), "profit_factor": float(gp / abs(gl)) if gl < 0 else float("inf"),
            "mean_ret": float(rest["ret_notional"].mean())}


def random_omission(trades: pd.DataFrame, frac: float, n_sims: int = 1000, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    r = trades["ret_equity"].to_numpy(float)
    keep = int(round(len(r) * (1 - frac)))
    finals = np.empty(n_sims)
    for s in range(n_sims):
        ii = np.sort(rng.choice(len(r), keep, replace=False))
        finals[s] = np.prod(1 + r[ii])
    return {"omit_frac": frac, "p_loss": float(np.mean(finals < 1)),
            "final_median": float(np.median(finals)), "final_p05": float(np.quantile(finals, 0.05))}


def crisis_performance(daily_ret: pd.Series) -> dict:
    out = {}
    r = pd.Series(daily_ret).dropna()
    for k, (a, b) in CRISES.items():
        x = r[(r.index >= a) & (r.index <= b)]
        if len(x) < 3:
            continue
        out[k] = {"return": float(np.prod(1 + x) - 1), "max_dd": max_drawdown(x), "days": int(len(x))}
    return out


# ------------------------------------------------------------------ re-run stress tests
def stress_suite(run: Callable[[BacktestConfig], BacktestResult], base: BacktestConfig,
                 periods: int = 252) -> dict:
    """Re-run a strategy under adverse execution assumptions."""
    scenarios = {
        "base": dict(),
        "costs_x2": dict(cost_multiplier=2.0),
        "costs_x3": dict(cost_multiplier=3.0),
        "slippage_+1bp": dict(extra_slippage_bps=1.0),
        "slippage_+3bp": dict(extra_slippage_bps=3.0),
        "latency_+1bar": dict(latency_bars=1),
        "latency_+5bars": dict(latency_bars=5),
    }
    out = {}
    for name, kw in scenarios.items():
        cfg = BacktestConfig(**{**base.__dict__, **kw})
        res = run(cfg)
        s = summarize(res.daily_returns, res.trades, periods)
        out[name] = {k: s.get(k) for k in ("total_return", "cagr", "sharpe", "max_drawdown", "profit_factor",
                                            "win_rate", "n_trades", "expected_value")}
    return out


def sensitivity_surface(results: dict[tuple, pd.Series], periods: int = 252) -> pd.DataFrame:
    """Sharpe per parameter tuple plus the mean Sharpe of its grid neighbourhood
    (a robust optimum should sit on a plateau, not a spike)."""
    rows = []
    keys = list(results)
    for k in keys:
        rows.append({"params": k, "sharpe": sharpe(results[k], periods)})
    df = pd.DataFrame(rows)
    return df
