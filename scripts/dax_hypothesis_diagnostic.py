"""Contamination diagnostic for the DAX40 hypothesis (RESEARCH_LOG 013).

The single DAX40 hypothesis was evaluated once on the holdout by the hypothesis engine. Part of
that holdout (2019-07-29..2020-06-12) was validation data in the void v1 scan (RESEARCH_LOG 009),
where the same condition was already the top result. This script re-runs the *same frozen*
configuration (the holdout guard logs the access; the hash is unchanged) and splits the holdout
into the part seen in v1 and the part never used by any scanner, with base and doubled costs.
It does not change or select anything.
"""
from __future__ import annotations

import json

import pandas as pd

from quant_engine.backtest.engine import Backtester, BacktestConfig
from quant_engine.backtest.metrics import summarize
from quant_engine.backtest.validation import HoldoutGuard, split_dev_holdout
from quant_engine.config import RESULTS_DIR
from quant_engine.data.instruments import get_instrument
from quant_engine.data.store import load_bars, risk_free_daily
from quant_engine.research.features import CONTINUOUS, RELATED, build_features, discretise
from quant_engine.research.hypotheses import ConditionalRule

SYM = "DAX40"
rep = json.loads((RESULTS_DIR / "hypotheses" / f"{SYM}.json").read_text())
summ = json.loads((RESULTS_DIR / "scanner" / f"{SYM}_summary.json").read_text())
h = rep["hypotheses"][0]
cfg = {"hypotheses": [x["params"] for x in rep["hypotheses"]]}
assert HoldoutGuard().unlock("hypothesis_engine", SYM, cfg), "guard refused: configuration differs"

inst = get_instrument(SYM)
bars = load_bars(SYM, "1m", rth_only=summ.get("rth_only", False))
dev, hold, boundary = split_dev_holdout(bars)
warm = bars[pd.DatetimeIndex(bars["tday"]) >= boundary - pd.Timedelta(days=30)]
rel = load_bars(RELATED[SYM], "1m")
rel = rel[(rel.index >= warm.index.min() - pd.Timedelta(hours=2)) & (rel.index <= warm.index.max())]
f = discretise(build_features(warm, SYM, rel), None, CONTINUOUS, thresholds=summ["thresholds"])
kw = dict(h["params"], thresholds=summ["thresholds"])
rf = risk_free_daily()
segments = {"seen_in_v1_validation": ("2019-07-29", "2020-06-13"), "never_used_by_any_scanner": ("2023-12-04", "2025-12-31"),
            "full_holdout": (str(boundary.date()), "2025-12-31")}
out = {"hypothesis": h["hypothesis"], "boundary": str(boundary.date()), "segments": {}}
for cm in (1.0, 2.0):
    res = Backtester(warm, inst, BacktestConfig(cost_multiplier=cm), risk_free=rf).run(ConditionalRule(**kw, features_frame=f))
    r = res.daily_returns
    t = res.trades
    for name, (a, b) in segments.items():
        m = (r.index >= pd.Timestamp(a)) & (r.index < pd.Timestamp(b))
        tt = t[(t["tday"] >= pd.Timestamp(a)) & (t["tday"] < pd.Timestamp(b))] if len(t) else t
        s = summarize(r[m], tt, inst.periods_per_year)
        out["segments"].setdefault(name, {})[f"costs_x{int(cm)}"] = {
            k: s.get(k) for k in ("start", "end", "n_days", "sharpe", "psr_0", "total_return", "max_drawdown", "n_trades",
                                  "win_rate", "profit_factor", "expected_value")}
(RESULTS_DIR / "hypotheses" / f"{SYM}_contamination_diagnostic.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str))
