"""Machine-learning forecasting with strict out-of-sample protocol.

Task: predict the sign (probability) and size of the forward ``horizon``-minute
log return on a decision grid, from causal features.

Protocol
--------
* Development data only (holdout untouched) for model comparison.
* Expanding-window walk-forward: retrain once per test block (e.g. yearly);
  training rows whose label window overlaps the test block are purged and an
  embargo is applied (Lopez de Prado 2018).
* Benchmarks: training-set base rate, and a 1-feature momentum logistic model.
* A model counts as adding value only if it beats the base rate on log loss
  with a Diebold-Mariano p < 0.05 AND its cost-adjusted trading rule is
  positive out of sample. Complex models (LSTM) are only reported against that bar.

Outputs probabilities, expected return (regression head / quantile models) and
uncertainty (LightGBM 10%/90% quantile regression -> predictive interval width).
"""
from __future__ import annotations

import json
import math
import time
import warnings

import numpy as np
import pandas as pd
from scipy import stats

from ..backtest.metrics import rows_per_year
from ..backtest.validation import split_dev_holdout
from ..config import RESULTS_DIR, SEED
from ..data.instruments import get_instrument
from ..data.store import load_bars
from ..research.features import RELATED, build_features, forward_returns
from ..research.scanner import round_trip_cost_return

ML_DIR = RESULTS_DIR / "ml"
ML_DIR.mkdir(parents=True, exist_ok=True)

NUM_FEATURES = ["mom30", "mom60", "vel5", "accel", "trend_er", "rvol_pct", "range_atr", "xasset_mom60", "gap",
                "volume_pct", "hour_sin", "hour_cos", "dow", "shock15", "mom240", "rv_ratio"]


def make_dataset(symbol: str, horizon: int = 60, grid: int = 15, start: str | None = None):
    inst = get_instrument(symbol)
    rth = inst.rth is not None
    bars = load_bars(symbol, "1m", rth_only=rth, start=start)
    dev, _, boundary = split_dev_holdout(bars)
    rel = None
    if RELATED.get(symbol):
        rb = load_bars(RELATED[symbol], "1m", start=start)
        rel = rb[rb.index <= dev.index.max()]
    f = build_features(dev, symbol, rel)
    c = np.log(dev["close"])
    f["mom240"] = c - c.shift(240)
    lr = c.diff()
    f["rv_ratio"] = lr.rolling(30).std() / lr.rolling(390).std()
    hr = pd.DatetimeIndex(dev["local"]).hour + pd.DatetimeIndex(dev["local"]).minute / 60
    f["hour_sin"] = np.sin(2 * np.pi * hr / 24)
    f["hour_cos"] = np.cos(2 * np.pi * hr / 24)
    f["dow"] = f["weekday"]
    y = forward_returns(dev, (horizon,), same_session=True)[f"fwd_{horizon}"]
    df = f.assign(y=y).iloc[::grid]
    feats = [c for c in NUM_FEATURES if c in df and df[c].notna().mean() > 0.5]
    df = df.dropna(subset=feats + ["y"])
    df = df[df["y"] != 0]
    df["label_end"] = df.index + pd.Timedelta(minutes=horizon)
    return df, feats, boundary


def _models(seed=SEED):
    from lightgbm import LGBMClassifier
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from xgboost import XGBClassifier

    return {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=500)),
        "random_forest": RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=200, n_jobs=4,
                                                random_state=seed),
        "xgboost": XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.03, subsample=0.8,
                                 colsample_bytree=0.8, min_child_weight=50, n_jobs=4, random_state=seed,
                                 eval_metric="logloss", verbosity=0),
        "lightgbm": LGBMClassifier(n_estimators=300, num_leaves=15, learning_rate=0.03, subsample=0.8,
                                   subsample_freq=1, colsample_bytree=0.8, min_child_samples=200, verbose=-1,
                                   random_state=seed, n_jobs=4),
    }


def _logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def diebold_mariano(loss_a, loss_b, h: int = 1) -> dict:
    """DM test on loss differential d = loss_a - loss_b (negative mean => a better)."""
    d = np.asarray(loss_a) - np.asarray(loss_b)
    n = len(d)
    m = d.mean()
    lags = max(h - 1, int(4 * (n / 100) ** (2 / 9)))
    e = d - m
    s = e @ e / n
    for L in range(1, lags + 1):
        s += 2 * (1 - L / (lags + 1)) * (e[L:] @ e[:-L]) / n
    t = m / math.sqrt(s / n) if s > 0 else 0.0
    return {"mean_diff": float(m), "dm_stat": float(t), "p_value": float(2 * stats.norm.sf(abs(t)))}


def walk_forward_ml(symbol: str, horizon: int = 60, grid: int = 15, test_years: int = 1, min_train_years: int = 3,
                    include_lstm: bool = True, start: str | None = None) -> dict:
    t0 = time.time()
    df, feats, boundary = make_dataset(symbol, horizon, grid, start)
    years = sorted(pd.DatetimeIndex(df.index).year.unique())
    test_years_list = years[min_train_years:]
    price = float(load_bars(symbol, "1m").close.median())
    cost = round_trip_cost_return(symbol, price)
    preds = []
    lstm_error = None
    emb = pd.Timedelta(minutes=horizon * 2)
    for ty in test_years_list[::test_years]:
        te = df[pd.DatetimeIndex(df.index).year.isin(range(ty, ty + test_years))]
        if len(te) < 200:
            continue
        t_start = te.index.min()
        tr = df[df["label_end"] < t_start - emb]  # purge + embargo
        if len(tr) < 2000:
            continue
        Xtr, ytr = tr[feats].to_numpy(), (tr["y"] > 0).astype(int).to_numpy()
        Xte, yte = te[feats].to_numpy(), (te["y"] > 0).astype(int).to_numpy()
        out = pd.DataFrame({"y": yte, "ret": te["y"].to_numpy(), "year": ty}, index=te.index)
        out["base_rate"] = ytr.mean()
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        # simple benchmark: one-feature logit on 60-min momentum. The feature is standardised first; unscaled
        # (|mom60| ~ 1e-3) the L2 penalty shrinks the slope to ~0 and the benchmark collapses to the base rate.
        mom_feat = feats.index("mom60") if "mom60" in feats else 0
        bm = make_pipeline(StandardScaler(), LogisticRegression()).fit(Xtr[:, [mom_feat]], ytr)
        out["momentum_logit"] = bm.predict_proba(Xte[:, [mom_feat]])[:, 1]
        for name, m in _models().items():
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m.fit(Xtr, ytr)
                out[name] = m.predict_proba(Xte)[:, 1]
        # expected return & uncertainty: LightGBM quantile regressors
        from lightgbm import LGBMRegressor

        q = {}
        for a in (0.1, 0.5, 0.9):
            r = LGBMRegressor(objective="quantile", alpha=a, n_estimators=200, num_leaves=15, learning_rate=0.03,
                              min_child_samples=300, verbose=-1, random_state=SEED, n_jobs=4)
            r.fit(Xtr, tr["y"].to_numpy())
            q[a] = r.predict(Xte)
        out["q10"], out["q50"], out["q90"] = q[0.1], q[0.5], q[0.9]
        if include_lstm:
            try:
                out["lstm"] = _lstm_predict(tr, te, feats)
            except Exception as exc:  # torch missing or failure -> recorded
                out["lstm"] = np.nan
                lstm_error = str(exc)
        preds.append(out)
    P = pd.concat(preds)
    model_cols = ["base_rate", "momentum_logit", "logistic", "random_forest", "xgboost", "lightgbm"]
    if include_lstm and P.get("lstm") is not None and P["lstm"].notna().any():
        model_cols.append("lstm")
    y = P["y"].to_numpy()
    from sklearn.metrics import roc_auc_score

    res = {}
    base_loss = _logloss(y, P["base_rate"].to_numpy())
    for mcol in model_cols:
        p = P[mcol].to_numpy()
        ok = np.isfinite(p)
        loss = _logloss(y[ok], p[ok])
        r = {"logloss": float(loss.mean()), "brier": float(np.mean((p[ok] - y[ok]) ** 2)),
             "accuracy": float(np.mean((p[ok] > 0.5) == y[ok])),
             "auc": float(roc_auc_score(y[ok], p[ok])) if len(np.unique(p[ok])) > 1 else 0.5}
        if mcol != "base_rate":
            r["dm_vs_base"] = diebold_mariano(loss, base_loss[ok], h=max(1, horizon // grid))
        # economic value: trade when |p - 0.5| > margin; one decision per grid point, net of cost
        for margin in (0.02, 0.05):
            sig = np.where(p > 0.5 + margin, 1, np.where(p < 0.5 - margin, -1, 0))
            pnl = sig * P["ret"].to_numpy() - np.abs(sig) * cost
            pnl = pnl[ok]
            daily = pd.Series(pnl, index=P.index[ok]).groupby(pd.DatetimeIndex(P.index[ok]).date).sum()
            r[f"trade_m{int(margin * 100)}"] = {
                "n_trades": int(np.abs(sig[ok]).sum()), "mean_net_bps": float(pnl[sig[ok] != 0].mean() * 1e4) if (sig[ok] != 0).any() else 0.0,
                "hit_rate": float(np.mean(np.sign(P["ret"].to_numpy()[ok][sig[ok] != 0]) == sig[ok][sig[ok] != 0])) if (sig[ok] != 0).any() else None,
                "daily_sharpe_ann": float(daily.mean() / daily.std() * np.sqrt(rows_per_year(daily.index))) if daily.std() > 0 else 0.0}
        res[mcol] = r
    # calibration (reliability) for the best tree model
    calib = {}
    for mcol in ("lightgbm", "logistic"):
        bins = pd.cut(P[mcol], [0, 0.45, 0.48, 0.5, 0.52, 0.55, 1])
        calib[mcol] = P.groupby(bins, observed=True)["y"].agg(["mean", "count"]).reset_index().astype(str).to_dict("records")
    # quantile model: interval coverage and expected-return information
    cover = float(np.mean((P["ret"] >= P["q10"]) & (P["ret"] <= P["q90"])))
    ic = float(stats.spearmanr(P["q50"], P["ret"]).statistic)
    best = min((m for m in model_cols if m != "base_rate"), key=lambda m: res[m]["logloss"])
    adds_value = {m: bool(res[m]["dm_vs_base"]["p_value"] < 0.05 and res[m]["dm_vs_base"]["mean_diff"] < 0
                          and res[m]["trade_m2"]["daily_sharpe_ann"] > 0) for m in model_cols if m != "base_rate"}
    report = {"symbol": symbol, "horizon_min": horizon, "grid_min": grid, "features": feats,
              "n_oos_predictions": int(len(P)), "oos_years": sorted(P["year"].unique().tolist()),
              "round_trip_cost": cost, "dev_end": str(boundary.date()), "models": res,
              "best_by_logloss": best, "adds_value_vs_base": adds_value, "any_model_adds_value": any(adds_value.values()),
              "quantile_model": {"coverage_10_90": cover, "spearman_ic_q50": ic,
                                 "mean_interval_width_bps": float((P["q90"] - P["q10"]).mean() * 1e4)},
              "calibration": calib, "lstm_error": lstm_error,
              "runtime_s": round(time.time() - t0, 1)}
    (ML_DIR / f"{symbol}_h{horizon}.json").write_text(json.dumps(report, indent=1, default=float))
    return report


def _lstm_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str], seq: int = 16, epochs: int = 4) -> np.ndarray:
    """Small LSTM classifier on sequences of the last ``seq`` grid observations."""
    import torch
    from torch import nn

    torch.manual_seed(SEED)
    mu, sd = tr[feats].mean(), tr[feats].std().replace(0, 1)
    def seqs(d):
        X = ((d[feats] - mu) / sd).clip(-5, 5).to_numpy(np.float32)
        idx = np.arange(seq - 1, len(X))
        S = np.stack([X[i - seq + 1:i + 1] for i in idx])
        return S, idx
    Str, itr = seqs(tr)
    ytr = (tr["y"].to_numpy()[itr] > 0).astype(np.float32)
    if len(Str) > 120_000:
        sel = np.random.default_rng(SEED).choice(len(Str), 120_000, replace=False)
        Str, ytr = Str[sel], ytr[sel]
    full = pd.concat([tr.iloc[-(seq - 1):], te])
    Ste, ite = seqs(full)

    class Net(nn.Module):
        def __init__(self, d):
            super().__init__()
            self.lstm = nn.LSTM(d, 32, batch_first=True)
            self.head = nn.Linear(32, 1)

        def forward(self, x):
            o, _ = self.lstm(x)
            return self.head(o[:, -1]).squeeze(-1)

    net = Net(len(feats))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=1e-4)
    lossf = nn.BCEWithLogitsLoss()
    Xt, Yt = torch.from_numpy(Str), torch.from_numpy(ytr)
    for _ in range(epochs):
        perm = torch.randperm(len(Xt))
        for b in range(0, len(Xt), 1024):
            ii = perm[b:b + 1024]
            opt.zero_grad()
            l = lossf(net(Xt[ii]), Yt[ii])
            l.backward()
            opt.step()
    with torch.no_grad():
        p = torch.sigmoid(net(torch.from_numpy(Ste))).numpy()
    return p[-len(te):]
