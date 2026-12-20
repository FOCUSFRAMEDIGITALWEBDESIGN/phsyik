"""Orchestrates the full research programme and writes all artefacts to results/."""
from __future__ import annotations

import json
import logging
import time
import traceback

import numpy as np
import pandas as pd

from ..backtest.study import STUDY_DIR, jsonable, run_study, run_vector_study
from ..config import RESULTS_DIR
from ..data.instruments import INSTRUMENTS
from .catalog import DAILY_STUDIES, EVENT_STUDIES

log = logging.getLogger(__name__)


def run_event_studies(only: list[str] | None = None, instruments: list[str] | None = None,
                      skip_existing: bool = False):
    done = []
    for spec in EVENT_STUDIES:
        if only and spec.study not in only:
            continue
        if instruments and spec.instrument not in instruments:
            continue
        if skip_existing and (RESULTS_DIR / "studies" / f"{spec.study}__{spec.instrument}.json").exists():
            continue
        t0 = time.time()
        try:
            rep = run_study(spec.study, spec.cls, spec.grid, spec.instrument, spec.tf, spec.rth_only,
                            base_params=spec.base_params, description=spec.description,
                            reference=spec.reference, start=spec.start)
            done.append((spec.study, spec.instrument, rep["verdict"], round(time.time() - t0)))
            log.info("DONE %s %s %s", spec.study, spec.instrument, rep["verdict"])
        except Exception:
            log.error("FAILED %s %s\n%s", spec.study, spec.instrument, traceback.format_exc())
            done.append((spec.study, spec.instrument, "ERROR", round(time.time() - t0)))
    return done


def run_daily_studies(only: list[str] | None = None):
    done = []
    for study, fn, label, grid, desc in DAILY_STUDIES:
        if only and study not in only:
            continue
        try:
            rep = run_vector_study(study, fn, grid, label, description=desc)
            done.append((study, label, rep["verdict"]))
        except Exception:
            log.error("FAILED %s %s\n%s", study, label, traceback.format_exc())
            done.append((study, label, "ERROR"))
    return done


def build_index() -> dict:
    """Summary table of all studies for the dashboard."""
    rows = []
    for p in sorted(STUDY_DIR.glob("*.json")):
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        dev = r.get("dev", {}).get("summary", {})
        wf = r.get("walk_forward", {}).get("summary", {})
        ho = r.get("holdout", {}).get("summary", {}) if r.get("holdout", {}).get("evaluated") else {}
        rows.append({
            "file": p.stem, "study": r["study"], "instrument": r["instrument"], "timeframe": r.get("timeframe"),
            "verdict": r["verdict"], "selected": r.get("selected_label"), "n_trials": r.get("n_trials"),
            "dev_sharpe": dev.get("sharpe"), "dev_cagr": dev.get("cagr"), "dev_mdd": dev.get("max_drawdown"),
            "dev_trades": dev.get("n_trades"), "dev_win_rate": dev.get("win_rate"),
            "dev_profit_factor": dev.get("profit_factor"), "wf_sharpe": wf.get("sharpe"),
            "dsr": (r.get("dsr") or {}).get("dsr"), "pbo": (r.get("pbo") or {}).get("pbo"),
            "costs_x2_sharpe": (r.get("stress", {}).get("costs_x2") or {}).get("sharpe"),
            "holdout_sharpe": ho.get("sharpe"), "holdout_return": ho.get("total_return"),
            "holdout_trades": ho.get("n_trades"), "holdout_win_rate": ho.get("win_rate"),
            "holdout_profit_factor": ho.get("profit_factor"),
            "reference": r.get("reference"),
        })
    idx = {"generated": pd.Timestamp.now("UTC").isoformat(), "studies": rows}
    (RESULTS_DIR / "index.json").write_text(json.dumps(jsonable(idx), indent=1))
    return idx
