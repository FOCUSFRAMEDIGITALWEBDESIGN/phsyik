"""Pre-registered forward test (paper only) for daily strategies with verdict CANDIDATE.

Why: a CANDIDATE passed every development check, but its holdout did not confirm it, and the
holdout is now used up. The only clean test left is data that did not exist when the
configuration was frozen. ``register`` freezes the configuration, the evaluation rules and the
start date *once* (the file is never overwritten); ``update`` recomputes the strategy on the
latest data and reports only returns from the start date on, together with the current target
positions for the paper account.

Nothing here sends orders anywhere. Positions are target notionals for a simulated account.
"""
from __future__ import annotations

import json

import pandas as pd

from ..backtest.metrics import max_drawdown, probabilistic_sharpe, rows_per_year, sharpe
from ..backtest.study import STUDY_DIR
from ..strategies.daily import COST_BPS, DAILY_REGISTRY, TSMOM_UNIVERSE
from .engine import PAPER_DIR

RULES = {
    "min_days": 365,
    "accept": "after at least 365 calendar days: total return > 0 after costs and PSR(SR > 0) >= 0.90",
    "abort": "drawdown from peak <= -20 % at any time (dev max drawdown was about -13.5 %)",
    "changes": "no parameter, universe or cost change during the test; any change starts a new registration",
}


def _path(study: str, label: str):
    return PAPER_DIR / f"forward_{study}__{label}.json"


def register(study: str = "tsmom", label: str = "MULTI_ASSET", capital_eur: float = 10_000.0) -> dict:
    """Freeze the selected configuration of a CANDIDATE daily study. Idempotent: an existing
    registration is returned unchanged."""
    p = _path(study, label)
    if p.exists():
        return json.loads(p.read_text())
    rep = json.loads((STUDY_DIR / f"{study}__{label}.json").read_text())
    if not str(rep.get("verdict", "")).startswith(("CANDIDATE", "ACCEPT")):
        raise ValueError(f"{study} {label} has verdict {rep.get('verdict')}; only CANDIDATE/ACCEPT can be forward-tested")
    fn = DAILY_REGISTRY[study]
    res = fn(rep["selected_params"])
    last = pd.DatetimeIndex(res["returns"].index).max()
    reg = {
        "study": study, "label": label, "strategy": fn.__name__, "params": rep["selected_params"],
        "source_verdict": rep["verdict"], "source_generated": rep.get("generated"),
        "universe": TSMOM_UNIVERSE if study == "tsmom" else None, "cost_bps_per_turnover": COST_BPS,
        "registered_at": pd.Timestamp.now("UTC").isoformat(),
        "data_last_date_at_registration": str(last.date()),
        # returns of days strictly after the last known date count
        "start_date": str((last + pd.Timedelta(days=1)).date()),
        "capital_eur": capital_eur, "rules": RULES,
    }
    p.write_text(json.dumps(reg, indent=1, default=str))
    return reg


def update(study: str = "tsmom", label: str = "MULTI_ASSET", refresh_data: bool = False) -> dict:
    reg = register(study, label)
    if refresh_data:  # pragma: no cover - network
        from ..data.sources import YAHOO_TICKERS, download_yahoo_daily

        download_yahoo_daily(YAHOO_TICKERS, force=True)
    fn = DAILY_REGISTRY[reg["study"]]
    res = fn(reg["params"])
    r = res["returns"].dropna()
    r.index = pd.DatetimeIndex(r.index)
    fwd = r[r.index >= pd.Timestamp(reg["start_date"])]
    cap = float(reg["capital_eur"])
    eq = cap * (1 + fwd).cumprod()
    W = res["weights"].ffill().fillna(0.0)
    w = W.iloc[-1]
    changed = W.diff().abs().sum(axis=1) > 0
    last_reb = W.index[changed][-1] if changed.any() else W.index[-1]
    # trailing lookback return of each asset on its own calendar at the last rebalance (the signal)
    lb = int(reg["params"].get("lookback", 252))
    from ..strategies.daily import load_closes

    px = load_closes(list(w.index))
    mom = {}
    for a in w.index:
        sa = px[a].dropna()
        sa = sa[sa.index <= last_reb]
        mom[a] = float(sa.iloc[-1] / sa.iloc[-1 - lb] - 1) if len(sa) > lb else None
    equity_now = float(eq.iloc[-1]) if len(eq) else cap
    positions = [{"asset": a, "weight": float(x), "side": "long" if x > 0 else "short" if x < 0 else "flat",
                  "lookback_return_at_rebalance": mom[a],
                  "target_notional_eur": float(x * equity_now)} for a, x in w.items()]
    ppy = rows_per_year(r.index)
    n = len(fwd)
    days = (fwd.index.max() - pd.Timestamp(reg["start_date"])).days + 1 if n else 0
    perf = {"n_days": n, "calendar_days": days, "total_return": float(eq.iloc[-1] / cap - 1) if n else 0.0,
            "sharpe": sharpe(fwd, ppy) if n > 2 else None, "psr_0": probabilistic_sharpe(fwd) if n > 2 else None,
            "max_drawdown": max_drawdown(fwd) if n > 1 else 0.0}
    status = "running"
    if n and perf["max_drawdown"] <= -0.20:
        status = "aborted (drawdown rule)"
    elif days >= RULES["min_days"]:
        ok = perf["total_return"] > 0 and (perf["psr_0"] or 0) >= 0.90
        status = "passed" if ok else "failed"
    elif n == 0:
        status = "waiting for first day after registration"
    out = {"registration": reg, "status": status, "data_last_date": str(r.index.max().date()),
           "periods_per_year": ppy, "performance": perf,
           "equity": {"t": [str(t.date()) for t in eq.index], "equity": [float(v) for v in eq]},
           "target_positions": positions, "gross_leverage": float(w.abs().sum()),
           "last_rebalance": str(pd.Timestamp(last_reb).date()),
           "rebalance_every_rows": int(reg["params"].get("rebalance", 21)),
           "updated": pd.Timestamp.now("UTC").isoformat(),
           "note": "Paper only. Weights are fractions of account equity; USD-denominated assets are not "
                   "currency-hedged in this simulation."}
    _path(reg["study"], reg["label"]).with_name(f"forward_{reg['study']}__{reg['label']}_status.json").write_text(
        json.dumps(out, indent=1, default=str))
    return out


def load_status(study: str = "tsmom", label: str = "MULTI_ASSET") -> dict | None:
    p = PAPER_DIR / f"forward_{study}__{label}_status.json"
    return json.loads(p.read_text()) if p.exists() else None
