"""Intraday seasonality: per-minute statistics and event-window studies (dev data only)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats

from ..analytics.stats import adjust_pvalues
from ..config import RESULTS_DIR
from ..data.calendar import ANCHORS, anchor_mask
from ..data.instruments import get_instrument
from ..data.store import load_bars
from ..backtest.validation import split_dev_holdout

SEAS_DIR = RESULTS_DIR / "seasonality"
SEAS_DIR.mkdir(parents=True, exist_ok=True)


def minute_profile(bars: pd.DataFrame, horizon: int = 30) -> pd.DataFrame:
    """Statistics for every local minute of day.

    ret: 1-minute log return of the bar (close_t / close_{t-1})
    continuation: P(sign(r_t) == sign(r_{t-1}) | r_{t-1} != 0)
    MFE/MAE: max favourable / adverse excursion over the next ``horizon`` minutes
    measured from the bar close, for a long position (in bps).
    """
    c = bars["close"]
    r = np.log(c).diff()
    prev = r.shift(1)
    same_day = pd.Series(pd.DatetimeIndex(bars["tday"])).eq(pd.Series(pd.DatetimeIndex(bars["tday"])).shift(1)).to_numpy()
    r = r.where(same_day)
    hi_f = bars["high"][::-1].rolling(horizon, min_periods=1).max()[::-1].shift(-1)
    lo_f = bars["low"][::-1].rolling(horizon, min_periods=1).min()[::-1].shift(-1)
    mfe = (hi_f / c - 1) * 1e4
    mae = (lo_f / c - 1) * 1e4
    d = pd.DataFrame({"m": bars["minute_of_day"].to_numpy(), "r": r.to_numpy() * 1e4,
                      "prev": prev.to_numpy(), "mfe": mfe.to_numpy(), "mae": mae.to_numpy()})
    d["cont"] = np.where((d["prev"] != 0) & (d["r"] != 0) & d["prev"].notna(),
                         (np.sign(d["prev"]) == np.sign(d["r"])).astype(float), np.nan)
    g = d.groupby("m")
    out = pd.DataFrame({
        "n": g["r"].count(), "mean_bps": g["r"].mean(), "median_bps": g["r"].median(), "std_bps": g["r"].std(),
        "p_up": g["r"].apply(lambda x: (x > 0).mean()), "p_down": g["r"].apply(lambda x: (x < 0).mean()),
        "abs_mean_bps": g["r"].apply(lambda x: x.abs().mean()),
        "abs_q90_bps": g["r"].apply(lambda x: x.abs().quantile(0.9)),
        "p_continuation": g["cont"].mean(), "mfe_bps": g["mfe"].mean(), "mae_bps": g["mae"].mean(),
    })
    out["t"] = out["mean_bps"] / (out["std_bps"] / np.sqrt(out["n"]))
    out["p"] = 2 * stats.t.sf(out["t"].abs(), df=(out["n"] - 1).clip(lower=1))
    out["p_bh"] = adjust_pvalues(out["p"].fillna(1).to_numpy(), "bh")
    out["p_reversal"] = 1 - out["p_continuation"]
    out.index.name = "minute_of_day"
    return out


def event_window(bars: pd.DataFrame, anchor: str, pre: int = 30, post: int = 120) -> dict:
    """Average cumulative return path and |return| path around an intraday anchor,
    plus directional persistence: P(sign(r[0,+60]) == sign(r[-5,0]))."""
    mask = anchor_mask(bars.index, anchor)
    idx = np.flatnonzero(mask)
    c = np.log(bars["close"].to_numpy())
    paths, absr, pers = [], [], []
    ts = bars.index.as_unit("ns").asi8
    for i in idx:
        a, b = i - pre, i + post
        if a < 5 or b >= len(c):
            continue
        # require contiguous minutes (no data gaps)
        if (ts[b] - ts[a]) / 6e10 > (pre + post) * 1.1:
            continue
        seg = c[a:b + 1] - c[i]
        paths.append(seg)
        absr.append(np.abs(np.diff(c[a - 1:b + 1])))
        pre5 = c[i] - c[i - 5]
        post60 = c[min(i + 60, b)] - c[i]
        if pre5 != 0 and post60 != 0:
            pers.append(float(np.sign(pre5) == np.sign(post60)))
    if not paths:
        return {"anchor": anchor, "n": 0}
    P = np.vstack(paths) * 1e4
    A = np.vstack(absr) * 1e4
    k = len(pers)
    p_pers = float(np.mean(pers)) if k else float("nan")
    return {"anchor": anchor, "n": int(P.shape[0]), "offsets": list(range(-pre, post + 1)),
            "mean_path_bps": P.mean(axis=0).round(3).tolist(), "median_path_bps": np.median(P, axis=0).round(3).tolist(),
            "abs_ret_bps": A.mean(axis=0).round(3).tolist(),
            "persistence_p": p_pers, "persistence_n": k,
            "persistence_binom_p": float(stats.binomtest(int(sum(pers)), k, 0.5).pvalue) if k else None,
            "post60_mean_bps": float(P[:, pre + 60].mean()) if P.shape[1] > pre + 60 else None,
            "post60_t": float(P[:, pre + 60].mean() / (P[:, pre + 60].std(ddof=1) / np.sqrt(len(P))))}


DEFAULT_ANCHORS = {
    "SPX500": ["ny_open", "us_macro_0830", "us_macro_1000", "fomc_1400", "ny_close"],
    "NDX100": ["ny_open", "us_macro_0830", "us_macro_1000", "fomc_1400", "ny_close"],
    "DAX40": ["xetra_open", "london_open", "ny_open", "us_macro_0830"],
    "XAUUSD": ["london_open", "gold_am_fix", "gold_pm_fix", "ny_open", "us_macro_0830", "wmr_fx_fix"],
    "EURUSD": ["london_open", "ny_open", "us_macro_0830", "wmr_fx_fix"],
    "GBPUSD": ["london_open", "ny_open", "us_macro_0830", "wmr_fx_fix"],
    "BTCUSD": ["london_open", "ny_open", "us_macro_0830"],
    "ETHUSD": ["london_open", "ny_open", "us_macro_0830"],
}


def run_seasonality(symbol: str) -> dict:
    inst = get_instrument(symbol)
    bars = load_bars(symbol, "1m")
    dev, _, boundary = split_dev_holdout(bars)
    prof = minute_profile(dev)
    events = {a: event_window(dev, a) for a in DEFAULT_ANCHORS.get(symbol, [])}
    # hour x weekday heatmap of mean 60-minute forward return (bps)
    c = np.log(dev["close"])
    fwd60 = (c.shift(-60) - c) * 1e4
    loc = pd.DatetimeIndex(dev["local"])
    hm = pd.DataFrame({"h": loc.hour, "wd": loc.weekday, "f": fwd60.to_numpy()}).dropna()
    heat_mean = hm.pivot_table(index="wd", columns="h", values="f", aggfunc="mean")
    heat_pup = hm.assign(u=(hm.f > 0).astype(float)).pivot_table(index="wd", columns="h", values="u", aggfunc="mean")
    heat_n = hm.pivot_table(index="wd", columns="h", values="f", aggfunc="count")
    out = {"symbol": symbol, "session_tz": inst.session_tz, "dev_end": str(boundary.date()),
           "profile": prof.reset_index().round(5).to_dict("list"),
           "n_minutes_bh_significant": int((prof["p_bh"] < 0.05).sum()),
           "events": events,
           "heatmap": {"weekdays": heat_mean.index.tolist(), "hours": heat_mean.columns.tolist(),
                       "mean_fwd60_bps": heat_mean.round(3).to_numpy().tolist(),
                       "p_up_fwd60": heat_pup.round(4).to_numpy().tolist(),
                       "n": heat_n.to_numpy().tolist()}}
    (SEAS_DIR / f"{symbol}.json").write_text(json.dumps(out, default=lambda x: None if x != x else x))
    return out
