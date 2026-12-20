"""Which strategy works in which market regime? (development data only)

For every study, the selected configuration's daily returns on the development
sample are joined with *lagged* (known before the trading day) regime labels of
the traded instrument: rule-based trend (up/down/sideways), volatility
(low/normal/high), shock days, and the filtered HMM state. Mean, Sharpe, hit
rate and a Welch t-test against the strategy's other days are reported, with
Benjamini-Hochberg correction across all strategy x regime cells.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
from scipy import stats

from ..analytics.regimes import fit_hmm, rule_regimes
from ..analytics.stats import adjust_pvalues
from ..backtest.study import STUDY_DIR
from ..config import RESULTS_DIR
from ..data.instruments import INSTRUMENTS, get_instrument
from ..data.store import daily_bars, yahoo_daily

_REG_CACHE: dict = {}


def instrument_regimes(symbol: str) -> pd.DataFrame:
    if symbol in _REG_CACHE:
        return _REG_CACHE[symbol]
    if symbol in INSTRUMENTS:
        inst = get_instrument(symbol)
        d = daily_bars(symbol, rth_only=inst.rth is not None)
    else:
        t = {"MULTI_ASSET": "SPY", "SPY_QQQ": "SPY", "EUR_GBP": "EURUSD=X", "BTC_ETH": "BTC-USD",
             "GLD_SPY": "SPY"}.get(symbol, symbol)
        d = yahoo_daily(t)[["open", "high", "low", "close"]]
    rr = rule_regimes(d)
    feats = pd.DataFrame({"rv20": rr["rv20"], "ret5": np.log(d["close"]).diff(5)}).dropna()
    try:
        h = fit_hmm(feats, 3, train_end=feats.index[int(len(feats) * 0.5)])
        rr["hmm"] = pd.Series(h["state"], index=feats.index).reindex(rr.index)
    except Exception:
        rr["hmm"] = np.nan
    # lag by one day: regime known at the previous close
    lag = rr[["trend", "vol", "shock", "hmm"]].shift(1)
    _REG_CACHE[symbol] = lag
    return lag


def run_regime_study() -> dict:
    rows = []
    for p in sorted(STUDY_DIR.glob("*__grid_daily.parquet")):
        study, inst = p.stem.split("__")[:2]
        js = STUDY_DIR / f"{study}__{inst}.json"
        if not js.exists():
            continue
        rep = json.loads(js.read_text())
        lab = rep.get("selected_label")
        R = pd.read_parquet(p)
        if lab not in R:
            continue
        r = R[lab]
        r.index = pd.DatetimeIndex(r.index).tz_localize(None).normalize()
        reg = instrument_regimes(inst)
        reg.index = pd.DatetimeIndex(reg.index).normalize()
        df = pd.DataFrame({"r": r}).join(reg, how="left")
        for dim in ("trend", "vol", "shock", "hmm"):
            for val, g in df.groupby(dim):
                other = df[df[dim] != val]["r"]
                x = g["r"]
                if len(x) < 30 or len(other) < 30:
                    continue
                t = stats.ttest_ind(x, other, equal_var=False)
                tm = stats.ttest_1samp(x, 0.0)
                rows.append({"study": study, "instrument": inst, "dimension": dim, "regime": str(val), "n_days": int(len(x)),
                             "mean_bps": float(x.mean() * 1e4), "sharpe": float(x.mean() / x.std() * math.sqrt(252)) if x.std() > 0 else 0.0,
                             "hit_rate": float((x[x != 0] > 0).mean()) if (x != 0).any() else None,
                             "t_vs_rest": float(t.statistic), "p_vs_rest": float(t.pvalue), "p_mean_zero": float(tm.pvalue)})
    T = pd.DataFrame(rows)
    if len(T):
        T["p_vs_rest_bh"] = adjust_pvalues(T["p_vs_rest"].fillna(1).to_numpy(), "bh")
        T["p_mean_zero_bh"] = adjust_pvalues(T["p_mean_zero"].fillna(1).to_numpy(), "bh")
    best = (T[T["p_mean_zero_bh"] < 0.05].sort_values("sharpe", ascending=False).to_dict("records") if len(T) else [])
    out = {"cells": T.to_dict("records"), "significant_positive_cells": [b for b in best if b["mean_bps"] > 0],
           "note": "Regimes lagged by one day; development data only; BH-corrected across all cells."}
    (RESULTS_DIR / "regimes.json").write_text(json.dumps(out, indent=1, default=lambda x: None))
    return out
