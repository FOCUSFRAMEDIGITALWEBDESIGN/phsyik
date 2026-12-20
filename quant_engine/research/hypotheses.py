"""Automated hypothesis engine.

Pipeline:  scanner (dev data) -> validated conditions -> ConditionalRule strategies
-> realistic event-driven backtest on dev -> deflation over *all* scanned tests
-> single holdout evaluation per hypothesis set -> accept / reject log.

Every generated hypothesis is recorded in ``results/hypotheses/<symbol>.json``
including the rejected ones, so the research log shows the full search.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from ..backtest.engine import Action, BacktestConfig, Backtester, PositionState, Strategy
from ..backtest.metrics import sharpe, summarize
from ..backtest.validation import HoldoutGuard, deflated_sharpe, split_dev_holdout
from ..config import RESULTS_DIR
from ..data.instruments import get_instrument
from ..data.store import load_bars, risk_free_daily
from .features import CONTINUOUS, RELATED, build_features, discretise

HYP_DIR = RESULTS_DIR / "hypotheses"
HYP_DIR.mkdir(parents=True, exist_ok=True)


class ConditionalRule(Strategy):
    """Enter in ``direction`` when all feature==level conditions hold on the decision
    grid; exit after ``horizon`` minutes (time exit) or at session end."""
    name = "conditional_rule"
    intraday = True
    every_bar_in_position = True

    def __init__(self, symbol: str, features: list[str], levels: list[str], direction: int, horizon: int,
                 thresholds: dict, sample_every: int = 5, stop_atr: float | None = None,
                 features_frame: pd.DataFrame | None = None):
        super().__init__(symbol=symbol, features=features, levels=levels, direction=direction, horizon=horizon,
                         sample_every=sample_every, stop_atr=stop_atr)
        self.thresholds = thresholds
        self._ff = features_frame

    def prepare(self, bars: pd.DataFrame) -> None:
        p = self.params
        if self._ff is not None and self._ff.index.equals(bars.index):
            f = self._ff
        else:
            rel = None
            if RELATED.get(p["symbol"]) and "xasset_mom60" in p["features"]:
                rb = load_bars(RELATED[p["symbol"]], "1m")
                rel = rb[(rb.index >= bars.index.min()) & (rb.index <= bars.index.max())]
            f = build_features(bars, p["symbol"], rel)
            f = discretise(f, None, [c for c in CONTINUOUS if c in p["features"]], thresholds=self.thresholds)
        cond = np.ones(len(bars), bool)
        for feat, lev in zip(p["features"], p["levels"]):
            cond &= (f[feat].astype("string") == str(lev)).fillna(False).to_numpy(bool)
        grid = (np.arange(len(bars)) % p["sample_every"]) == 0
        self._mask = cond & grid
        self.ts = bars.index.as_unit("ns").asi8

    def decision_mask(self):
        return self._mask

    def on_bar(self, i: int, st: PositionState):
        p = self.params
        if st.qty == 0:
            if self._mask[i]:
                return Action(target=float(p["direction"]), tag="cond_entry")
            return None
        held_min = (self.ts[i] - self.ts[st.entry_index]) / 6e10 + 1
        if held_min >= p["horizon"]:
            return Action(target=0.0, tag="time_exit")
        return None


def hypothesis_verdict(rec: dict) -> str:
    """Same logic as the strategy studies (RESEARCH_LOG 013): development evidence must survive the
    deflation over *all* scanned tests (DSR >= 0.95) and doubled costs; the holdout then confirms
    (ACCEPT) or not (CANDIDATE). An earlier version labelled CANDIDATE on a positive holdout Sharpe
    alone, without the DSR gate."""
    dev_ok = ((rec["dev_backtest"].get("sharpe") or 0) > 0 and (rec.get("dev_costs_x2_sharpe") or 0) > 0
              and (rec.get("dsr_all_tests") or 0) >= 0.95)
    h = rec.get("holdout") or {}
    if dev_ok and (h.get("total_return") or 0) > 0 and (h.get("psr_0") or 0) >= 0.90:
        return "ACCEPT"
    return "CANDIDATE" if dev_ok else "REJECT"


def relabel_all() -> dict:
    """Recompute verdicts of stored hypothesis reports from their stored numbers (no data access)."""
    changed = {}
    for p in sorted(HYP_DIR.glob("*.json")):
        if p.name.endswith("_diagnostic.json"):
            continue
        rep = json.loads(p.read_text())
        for rec in rep.get("hypotheses", []):
            v = hypothesis_verdict(rec)
            if v != rec.get("verdict"):
                changed[f"{rep['symbol']}: {rec['hypothesis']}"] = (rec.get("verdict"), v)
                rec.setdefault("verdict_history", []).append({"old": rec.get("verdict"), "new": v,
                                                              "reason": "harmonised verdict rule (RESEARCH_LOG 013)"})
                rec["verdict"] = v
        p.write_text(json.dumps(rep, indent=1, default=lambda x: None))
    return changed


def generate_and_test(symbol: str, max_hypotheses: int = 12, evaluate_holdout: bool = True) -> dict:
    """Turn validated scanner conditions into strategies and test them."""
    scan_path = RESULTS_DIR / "scanner" / f"{symbol}_scan.parquet"
    summ = json.loads((RESULTS_DIR / "scanner" / f"{symbol}_summary.json").read_text())
    T = pd.read_parquet(scan_path)
    n_tests_total = int(summ["n_tests"])
    cand = T[T["validated"]].copy()
    # de-duplicate: keep the best horizon per (features, levels)
    cand = cand.sort_values("ev_val", ascending=False).drop_duplicates(["features", "levels"]).head(max_hypotheses)
    inst = get_instrument(symbol)
    rth = summ.get("rth_only", False)
    bars = load_bars(symbol, "1m", rth_only=rth)
    dev, hold, boundary = split_dev_holdout(bars)
    rf = risk_free_daily()
    rel_all = load_bars(RELATED[symbol], "1m") if RELATED.get(symbol) else None

    def feats_for(b):
        rel = None
        if rel_all is not None:
            rel = rel_all[(rel_all.index >= b.index.min() - pd.Timedelta(hours=2)) & (rel_all.index <= b.index.max())]
        f = build_features(b, symbol, rel)
        return discretise(f, None, CONTINUOUS, thresholds=summ["thresholds"])

    f_dev = feats_for(dev)
    out = []
    for _, row in cand.iterrows():
        feats = row["features"].split("&")
        levels = row["levels"].split("&")
        kw = dict(symbol=symbol, features=feats, levels=levels, direction=int(row["direction"]),
                  horizon=int(row["horizon"]), thresholds=summ["thresholds"], sample_every=summ.get("sample_every", 5))
        res = Backtester(dev, inst, BacktestConfig(), risk_free=rf).run(ConditionalRule(**kw, features_frame=f_dev))
        s = summarize(res.daily_returns, res.trades, inst.periods_per_year)
        res2 = Backtester(dev, inst, BacktestConfig(cost_multiplier=2.0), risk_free=rf).run(
            ConditionalRule(**kw, features_frame=f_dev))
        s2 = summarize(res2.daily_returns, res2.trades, inst.periods_per_year)
        dsr = deflated_sharpe(res.daily_returns, n_trials=n_tests_total)
        rec = {"hypothesis": f"{row['features']}={row['levels']} -> {'long' if row['direction'] > 0 else 'short'} {int(row['horizon'])}m",
               "params": {k: v for k, v in kw.items() if k != "thresholds"},
               "scanner": {k: (float(row[k]) if isinstance(row[k], (int, float, np.floating, np.integer)) else row[k])
                           for k in ["mean_disc", "p_up_disc", "p_adj_bh", "ev_disc", "mean_val", "p_val", "ev_val"]},
               "dev_backtest": {k: s.get(k) for k in ["sharpe", "cagr", "max_drawdown", "n_trades", "win_rate",
                                                      "profit_factor", "expected_value", "psr_0"]},
               "dev_costs_x2_sharpe": s2.get("sharpe"), "dsr_all_tests": dsr.get("dsr"),
               "n_trials_for_dsr": n_tests_total}
        out.append(rec)
    # holdout: evaluate the frozen set once
    hold_res = {}
    if evaluate_holdout and out:
        guard = HoldoutGuard()
        cfg = {"hypotheses": [r["params"] for r in out]}
        if guard.unlock("hypothesis_engine", symbol, cfg):
            warm = bars[pd.DatetimeIndex(bars["tday"]) >= boundary - pd.Timedelta(days=30)]
            f_h = feats_for(warm)
            for rec in out:
                kw = dict(rec["params"], thresholds=summ["thresholds"])
                r = Backtester(warm, inst, BacktestConfig(), risk_free=rf).run(ConditionalRule(**kw, features_frame=f_h))
                hr = r.daily_returns[r.daily_returns.index >= boundary]
                ht = r.trades[r.trades["tday"] >= boundary] if len(r.trades) else r.trades
                hs = summarize(hr, ht, inst.periods_per_year)
                rec["holdout"] = {k: hs.get(k) for k in ["sharpe", "total_return", "n_trades", "win_rate",
                                                         "profit_factor", "psr_0", "max_drawdown"]}
            hold_res = {"evaluated": True, "boundary": str(boundary.date())}
        else:
            hold_res = {"evaluated": False, "refused": True}
    for rec in out:
        rec["verdict"] = hypothesis_verdict(rec)
    report = {"symbol": symbol, "n_tests_scanned": n_tests_total, "n_validated": int(T["validated"].sum()),
              "n_tested_as_strategy": len(out), "holdout": hold_res, "hypotheses": out}
    (HYP_DIR / f"{symbol}.json").write_text(json.dumps(report, indent=1, default=lambda x: None))
    return report
