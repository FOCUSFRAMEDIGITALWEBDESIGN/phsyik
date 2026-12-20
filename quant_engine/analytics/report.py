"""Per-instrument quantitative diagnostics (development data only) -> results/analytics/<sym>.json"""
from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from ..backtest.validation import holdout_boundary
from ..config import RESULTS_DIR
from ..data.instruments import get_instrument
from ..data.store import daily_bars, load_bars
from . import bayes, regimes, timeseries as ts

AN_DIR = RESULTS_DIR / "analytics"
AN_DIR.mkdir(parents=True, exist_ok=True)
log = logging.getLogger(__name__)


def _safe(fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception as exc:  # keep the report going, record the failure
        log.warning("%s failed: %s", getattr(fn, "__name__", fn), exc)
        return {"error": str(exc)}


def analyse_instrument(symbol: str) -> dict:
    inst = get_instrument(symbol)
    d = daily_bars(symbol, rth_only=inst.rth is not None)
    b = holdout_boundary(d.index)
    d = d[d.index < b]
    r = np.log(d["close"]).diff().dropna()
    periods = inst.periods_per_year
    out: dict = {"symbol": symbol, "dev_end": str(b.date()), "n_days": int(len(r))}
    out["returns"] = {"ann_mean": float(r.mean() * periods), "ann_vol": float(r.std() * np.sqrt(periods)),
                      **_safe(lambda: __import__("quant_engine.analytics.stats", fromlist=["normality"]).normality(r))}
    out["stationarity_returns"] = _safe(ts.adf_kpss, r)
    out["stationarity_logprice"] = _safe(ts.adf_kpss, np.log(d["close"]))
    out["ljung_box_returns"] = _safe(ts.ljung_box, r)
    out["ljung_box_sq_returns"] = _safe(ts.ljung_box, r ** 2)
    out["variance_ratios"] = [_safe(ts.variance_ratio, r, q) for q in (2, 5, 10, 20)]
    out["hurst_daily"] = _safe(ts.hurst_exponent, np.log(d["close"]))
    vm = _safe(ts.compare_vol_models, r)
    out["volatility_models"] = vm
    g = _safe(ts.fit_garch, r, "GJR")
    if isinstance(g, dict) and "cond_vol" in g:
        cv = g.pop("cond_vol")
        out["garch_cond_vol"] = {"t": [str(x.date()) for x in cv.index[::5]], "v": (cv.iloc[::5] * np.sqrt(periods)).round(5).tolist()}
    out["ou_logprice"] = _safe(ts.fit_ou, np.log(d["close"]))
    out["evt_left"] = _safe(ts.evt_pot, r, "left")
    out["evt_right"] = _safe(ts.evt_pot, r, "right")
    out["fourier_returns"] = _safe(ts.periodogram_cycles, r)
    out["change_points_vol"] = _safe(ts.change_points, (r ** 2).rolling(5).mean().dropna(), "l2", None, 30)
    out["markov_chain"] = _safe(lambda: _markov(r))
    out["bayes_daily_mean"] = _safe(bayes.normal_mean_posterior, r.to_numpy())
    out["bayes_factor_mean"] = _safe(bayes.bayes_factor_mean_zero, r.to_numpy())
    out["mi_lag1"] = _safe(ts.mutual_information, r.shift(1), r, 100)
    out["mi_absret_lag1"] = _safe(ts.mutual_information, r.abs().shift(1), r.abs(), 100)
    # intraday (1h) diagnostics on a recent dev window
    try:
        h1 = load_bars(symbol, "1h")
        h1 = h1[pd.DatetimeIndex(h1["tday"]) < b]
        rh = np.log(h1["close"]).diff().dropna()
        out["intraday_1h"] = {"variance_ratios": [ts.variance_ratio(rh, q) for q in (2, 4, 8, 24)],
                              "hurst": ts.hurst_exponent(np.log(h1["close"])),
                              "fourier": ts.periodogram_cycles(rh.iloc[-20000:].abs())}
    except Exception as exc:
        out["intraday_1h"] = {"error": str(exc)}
    # regimes: rule-based + HMM (fitted on first 60% of dev, filtered forward)
    rr = regimes.rule_regimes(d)
    feats = pd.DataFrame({"rv20": rr["rv20"], "ret5": np.log(d["close"]).diff(5)}).dropna()
    train_end = feats.index[int(len(feats) * 0.6)]
    hmm = _safe(regimes.fit_hmm, feats, 3, train_end)
    out["regimes_rule"] = {"trend_share": rr["trend"].value_counts(normalize=True).to_dict(),
                           "vol_share": rr["vol"].value_counts(normalize=True).to_dict(),
                           "shock_days": int(rr["shock"].sum()),
                           "trend_transitions": regimes.markov_transition(rr["trend"]).round(4).to_dict()}
    if isinstance(hmm, dict) and "probs" in hmm:
        st = pd.Series(hmm["state"], index=feats.index)
        nxt = r.shift(-1).reindex(st.index)
        out["regimes_hmm"] = {"transmat": np.round(hmm["transmat"], 4).tolist(),
                              "means": hmm["means"].round(6).to_dict("list"), "bic": hmm["bic"],
                              "state_next_day_return": pd.DataFrame({"s": st, "n": nxt}).groupby("s")["n"].agg(
                                  ["mean", "std", "count"]).reset_index().to_dict("records"),
                              "series": {"t": [str(x.date()) for x in st.index[::3]], "state": st.iloc[::3].tolist()}}
        rr2 = rr.reindex(feats.index)
        out["regime_series"] = {"t": [str(x.date()) for x in rr2.index[::3]],
                                "trend": rr2["trend"].iloc[::3].fillna("na").tolist(),
                                "vol": rr2["vol"].iloc[::3].fillna("na").tolist()}
    (AN_DIR / f"{symbol}.json").write_text(json.dumps(out, default=_jd, indent=1))
    return out


def _markov(r):
    m = regimes.markov_return_chain(r)
    return {"transmat": m["transmat"].round(4).to_dict(), "conditional": m["conditional"].round(6).reset_index().to_dict("records"),
            "p_independence": m["p_independence"]}


def _jd(x):
    if isinstance(x, (np.floating,)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (pd.Timestamp,)):
        return str(x)
    return str(x)
