"""Automated conditional-probability alpha scanner.

For every condition C (single feature level, or pair of feature levels) and
horizon h it estimates, on the development data only:

    P(R_h > 0 | C), P(R_h < 0 | C), E[R_h | C], Std[R_h | C],
    EV after round-trip costs (in the favourable direction),
    day-clustered t-statistic and p-value, 95% confidence interval,
    Bayesian posterior P(mu > 0) with a sceptical prior.

Data snooping is controlled by
  1. a discovery / validation split inside the development sample (60/40, by time),
  2. Benjamini-Hochberg FDR across *all* tested condition x horizon pairs,
  3. requiring the effect to keep sign and significance (p<0.05) in validation,
  4. requiring positive EV after modelled costs in both samples.
The final 20% holdout is never touched by the scanner.
"""
from __future__ import annotations

import itertools
import json
import math
import time

import numpy as np
import pandas as pd
from scipy import stats

from ..analytics.stats import adjust_pvalues
from ..config import HORIZONS_MIN, RESULTS_DIR
from ..data.instruments import get_instrument
from ..data.store import load_bars
from ..backtest.validation import split_dev_holdout
from .features import CATEGORICAL, CONTINUOUS, RELATED, build_features, discretise, forward_returns

SCAN_DIR = RESULTS_DIR / "scanner"
SCAN_DIR.mkdir(parents=True, exist_ok=True)


def round_trip_cost_return(symbol: str, price: float) -> float:
    cs = get_instrument(symbol).cost
    per_side = 0.5 * (cs.spread_abs + cs.spread_bps * 1e-4 * price) + cs.slippage_abs + cs.slippage_bps * 1e-4 * price
    return 2 * per_side / price + 2 * cs.commission_bps * 1e-4


def _cond_stats(df: pd.DataFrame, keys: list[str], hcols: list[str]) -> pd.DataFrame:
    """Per-condition statistics: pooled mean (= expected return per signal) with a
    cluster-robust standard error (clusters = trading days), which accounts for
    overlapping horizons and intraday dependence.

    Note (RESEARCH_LOG 004): an earlier version used the unweighted mean of daily
    means, which over-weights days with a single signal and overstated EV ~10x.
    """
    rows = []
    grp_keys = [df[k] for k in keys]
    g_raw = df.groupby(grp_keys, observed=True)[hcols]
    n_raw = g_raw.count()
    m = g_raw.mean()
    med = g_raw.median()
    sd_raw = g_raw.std(ddof=1)
    pos = df[hcols].gt(0).groupby(grp_keys, observed=True).sum()
    neg = df[hcols].lt(0).groupby(grp_keys, observed=True).sum()
    day_sum = df.groupby(keys + ["tday"], observed=True)[hcols].sum()
    day_cnt = df.groupby(keys + ["tday"], observed=True)[hcols].count()
    lvl = list(range(len(keys)))
    nd = day_cnt.gt(0).groupby(level=lvl, observed=True).sum()
    for h in hcols:
        # cluster residual sums s_d = sum_i (x_i - m) within day d
        mm = m[h].reindex(day_sum.index.droplevel(-1)).to_numpy()
        resid = day_sum[h].to_numpy() - day_cnt[h].to_numpy() * mm
        r2 = pd.Series(resid ** 2, index=day_sum.index).groupby(level=lvl, observed=True).sum()
        G = nd[h].clip(lower=2)
        var = r2 / (n_raw[h].astype(float) ** 2) * G / (G - 1)
        se = np.sqrt(var)
        t = m[h] / se.replace(0, np.nan)
        p = 2 * stats.t.sf(np.abs(t), df=np.maximum(nd[h] - 1, 1))
        d = pd.DataFrame({"mean": m[h], "median": med[h], "std": sd_raw[h], "n": n_raw[h], "n_days": nd[h],
                          "p_up": pos[h] / n_raw[h], "p_down": neg[h] / n_raw[h], "t": t, "p": p,
                          "ci_lo": m[h] - 1.96 * se, "ci_hi": m[h] + 1.96 * se})
        d["horizon"] = int(h.split("_")[1])
        rows.append(d)
    out = pd.concat(rows)
    out.index = out.index.map(lambda ix: ix if isinstance(ix, tuple) else (ix,))
    return out


def scan(symbol: str, horizons=HORIZONS_MIN, sample_every: int = 5, pairs: bool = True,
         min_days: int = 60, rth_only: bool | None = None, start: str | None = None) -> dict:
    t0 = time.time()
    inst = get_instrument(symbol)
    if rth_only is None:
        rth_only = inst.rth is not None
    bars = load_bars(symbol, "1m", rth_only=rth_only, start=start)
    dev, _hold, boundary = split_dev_holdout(bars)
    related = None
    if RELATED.get(symbol):
        try:
            rb = load_bars(RELATED[symbol], "1m", start=start)
            related = rb[rb.index < dev.index.max() + pd.Timedelta(minutes=1)]
        except Exception:
            related = None
    feats = build_features(dev, symbol, related)
    fwd = forward_returns(dev, horizons, same_session=True)
    df = pd.concat([feats, fwd], axis=1)
    df = df.iloc[::sample_every].copy()  # decision grid
    tdays = pd.DatetimeIndex(df["tday"])
    ud = tdays.unique().sort_values()
    split_day = ud[int(len(ud) * 0.6)]
    disc_mask = (tdays < split_day)
    df = discretise(df, np.asarray(disc_mask), CONTINUOUS)
    thresholds = df.attrs.get("thresholds", {})
    hcols = [f"fwd_{h}" for h in horizons]
    feats_used = [c for c in CATEGORICAL + CONTINUOUS if df[c].notna().mean() > 0.5]
    for c in feats_used:
        df[c] = df[c].astype("string")
    price = float(dev["close"].median())
    cost = round_trip_cost_return(symbol, price)

    conds = [[c] for c in feats_used]
    if pairs:
        pair_feats = [c for c in feats_used if c not in ("month",)]
        conds += [list(p) for p in itertools.combinations(pair_feats, 2)]

    results = []
    for keys in conds:
        sub = df.dropna(subset=keys)
        parts = {}
        for name, mask in (("disc", disc_mask[df.index.get_indexer(sub.index)]),
                           ("val", ~disc_mask[df.index.get_indexer(sub.index)])):
            parts[name] = _cond_stats(sub[mask], keys, hcols)
        a, b = parts["disc"], parts["val"]
        a = a.set_index("horizon", append=True)
        b = b.set_index("horizon", append=True)
        j = a.join(b, lsuffix="_disc", rsuffix="_val", how="left")
        j["features"] = "&".join(keys)
        j["levels"] = [ "&".join(map(str, ix[:-1])) for ix in j.index]
        j["horizon"] = [ix[-1] for ix in j.index]
        results.append(j.reset_index(drop=True))
    R = pd.concat(results, ignore_index=True)
    R = R[R["n_days_disc"] >= min_days].copy()
    R["direction"] = np.sign(R["mean_disc"]).astype(int)
    R["ev_disc"] = R["direction"] * R["mean_disc"] - cost
    R["ev_val"] = R["direction"] * R["mean_val"] - cost
    R["p_adj_bh"] = adjust_pvalues(R["p_disc"].fillna(1).to_numpy(), "bh")
    R["p_adj_holm"] = adjust_pvalues(R["p_disc"].fillna(1).to_numpy(), "holm")
    R["val_same_sign"] = np.sign(R["mean_val"]) == R["direction"]
    R["validated"] = ((R["p_adj_bh"] < 0.05) & R["val_same_sign"] & (R["p_val"] < 0.05)
                      & (R["ev_disc"] > 0) & (R["ev_val"] > 0))
    R["significant_disc_only"] = (R["p_adj_bh"] < 0.05)
    # Bayesian shrinkage: posterior mean with N(0, tau^2) prior, tau = cost scale
    se = (R["ci_hi_disc"] - R["ci_lo_disc"]) / (2 * 1.96)
    tau = cost
    w = tau ** 2 / (tau ** 2 + se ** 2)
    R["post_mean"] = w * R["mean_disc"]
    R["post_p_gt_0"] = stats.norm.sf(0, loc=R["post_mean"], scale=np.sqrt(w) * se)

    summary = {
        "symbol": symbol, "rth_only": rth_only, "dev_end": str(boundary.date()), "split_day": str(split_day.date()),
        "n_samples": int(len(df)), "n_tests": int(len(R)), "round_trip_cost": cost,
        "n_bh_significant_disc": int(R["significant_disc_only"].sum()),
        "n_validated": int(R["validated"].sum()),
        "n_validated_ev_positive": int(R["validated"].sum()),
        "features": feats_used, "horizons": list(horizons), "runtime_s": round(time.time() - t0, 1),
        "thresholds": thresholds, "sample_every": sample_every,
    }
    out_cols = ["features", "levels", "horizon", "direction", "n_disc", "n_days_disc", "mean_disc", "median_disc",
                "std_disc", "p_up_disc", "p_down_disc", "t_disc", "p_disc", "ci_lo_disc", "ci_hi_disc", "p_adj_bh",
                "p_adj_holm", "ev_disc", "n_days_val", "mean_val", "p_up_val", "p_down_val", "t_val", "p_val",
                "ev_val", "post_mean", "post_p_gt_0", "validated"]
    R = R[out_cols].sort_values("p_disc")
    R.to_parquet(SCAN_DIR / f"{symbol}_scan.parquet")
    top = R.head(300)
    (SCAN_DIR / f"{symbol}_summary.json").write_text(json.dumps(summary, indent=1))
    return {"summary": summary, "table": R, "top": top}
