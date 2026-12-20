"""End-to-end strategy study: grid on development data -> walk-forward -> PBO -> DSR ->
robustness -> single guarded holdout evaluation -> verdict -> JSON report."""
from __future__ import annotations

import itertools
import json
import logging
import math
import os
import multiprocessing as mp
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import RESULTS_DIR, SEED
from ..data.instruments import get_instrument
from ..data.store import load_bars, risk_free_daily
from .engine import BacktestConfig, Backtester
from .metrics import rows_per_year, probabilistic_sharpe, sharpe, summarize, yearly_table
from .robustness import (crisis_performance, mc_block_bootstrap_returns, mc_trade_resample,
                         random_omission, remove_top_trades, stress_suite)
from .validation import (HoldoutGuard, deflated_sharpe, pbo_cscv, split_dev_holdout,
                         walk_forward, walk_forward_windows)

log = logging.getLogger(__name__)
STUDY_DIR = RESULTS_DIR / "studies"
STUDY_DIR.mkdir(parents=True, exist_ok=True)

# ---- verdict thresholds (pre-registered, see docs/METHODOLOGY.md)
CRIT = {"wf_psr": 0.95, "dsr": 0.95, "pbo": 0.5, "holdout_psr": 0.90}

_G: dict = {}  # worker globals (fork-inherited)


def _run_one(args):
    params, cfg_kw = args
    bars, inst, rf, cls = _G["bars"], _G["inst"], _G["rf"], _G["cls"]
    bt = Backtester(bars, inst, BacktestConfig(**cfg_kw), risk_free=rf)
    res = bt.run(cls(**params))
    return res.daily_returns, len(res.trades)


def param_grid(grid: dict) -> list[dict]:
    keys = list(grid)
    return [dict(zip(keys, v)) for v in itertools.product(*[grid[k] for k in keys])]


def _label(p: dict, varying: list[str]) -> str:
    return ",".join(f"{k}={p[k]}" for k in varying) or "default"


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if not math.isfinite(f) else f
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def _equity_points(r: pd.Series, max_points: int = 1500) -> dict:
    r = r.dropna()
    eq = (1 + r).cumprod()
    step = max(1, len(eq) // max_points)
    e = eq.iloc[::step]
    dd = (eq / eq.cummax() - 1).iloc[::step]
    return {"t": [str(x.date()) for x in e.index], "equity": e.round(6).tolist(), "drawdown": dd.round(6).tolist()}


def run_study(study: str, strategy_cls, grid: dict, instrument: str, tf: str = "1m",
              rth_only: bool = False, base_params: dict | None = None, wf_train_days: int = 756,
              wf_test_days: int = 252, evaluate_holdout: bool = True, n_mc: int = 10_000,
              workers: int = 4, description: str = "", reference: dict | None = None,
              start: str | None = None) -> dict:
    t0 = time.time()
    inst = get_instrument(instrument)
    periods = inst.periods_per_year
    base_params = base_params or {}
    bars_all = load_bars(instrument, tf, rth_only=rth_only, start=start)
    dev, hold, boundary = split_dev_holdout(bars_all)
    rf = risk_free_daily()
    combos = [{**base_params, **p} for p in param_grid(grid)]
    varying = [k for k in grid if len(grid[k]) > 1]
    labels = [_label(p, varying) for p in combos]
    base_cfg = BacktestConfig()

    # ---------------- 1. grid on development data only
    _G.update(bars=dev, inst=inst, rf=rf, cls=strategy_cls)
    workers = int(os.environ.get("QE_WORKERS", workers))  # lower on memory-constrained machines
    jobs = [(p, base_cfg.__dict__) for p in combos]
    if workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
            outs = list(ex.map(_run_one, jobs))
    else:
        outs = [_run_one(j) for j in jobs]
    R = pd.DataFrame({lab: o[0] for lab, o in zip(labels, outs)}).fillna(0.0)
    ntr = {lab: o[1] for lab, o in zip(labels, outs)}
    grid_tbl = []
    for lab, p in zip(labels, combos):
        r = R[lab]
        grid_tbl.append({"label": lab, **{k: p[k] for k in varying}, "sharpe": sharpe(r, periods),
                         "total_return": float(np.prod(1 + r) - 1), "n_trades": ntr[lab],
                         "max_dd": float(((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min())})
    grid_df = pd.DataFrame(grid_tbl)

    # ---------------- 2. walk-forward selection on dev
    wins = walk_forward_windows(R.index, wf_train_days, wf_test_days)
    wf = walk_forward(R, wins) if len(R.columns) > 1 else {"oos_returns": R.iloc[:, 0][R.index >= wins[0].test_start] if wins else R.iloc[:, 0], "selections": []}
    wf_r = wf["oos_returns"]
    wf_sum = summarize(wf_r, None, periods) if len(wf_r) > 20 else {}

    # ---------------- 3. PBO and DSR
    pbo = pbo_cscv(R.to_numpy(), S=16) if R.shape[1] >= 4 else {"pbo": None, "note": "grid too small"}
    best_lab = grid_df.sort_values("sharpe", ascending=False).iloc[0]["label"]
    best = combos[labels.index(best_lab)]
    trial_sr = [x / math.sqrt(periods) for x in grid_df["sharpe"]]
    dsr = deflated_sharpe(R[best_lab], n_trials=len(combos), trial_sharpes=trial_sr if len(combos) > 1 else None)

    # ---------------- 4. full diagnostics of selected config on dev
    bt = Backtester(dev, inst, base_cfg, risk_free=rf)
    res = bt.run(strategy_cls(**best))
    dev_sum = summarize(res.daily_returns, res.trades, periods, res.daily["exposure"])
    trades = res.trades

    def rerun(cfg):
        return Backtester(dev, inst, cfg, risk_free=rf).run(strategy_cls(**best))

    stress = stress_suite(rerun, base_cfg, periods)
    robustness = {}
    if len(trades) >= 5:
        robustness["mc_trades"] = mc_trade_resample(trades["ret_equity"], n_sims=n_mc)
        robustness["remove_top_1pct"] = remove_top_trades(trades, 0.01)
        robustness["remove_top_5pct"] = remove_top_trades(trades, 0.05)
        robustness["omit_10pct"] = random_omission(trades, 0.10)
        robustness["omit_25pct"] = random_omission(trades, 0.25)
    robustness["mc_block_bootstrap"] = mc_block_bootstrap_returns(res.daily_returns, n_sims=n_mc, periods=periods)
    robustness["crises_dev"] = crisis_performance(res.daily_returns)

    # ---------------- 5. holdout (guarded, once)
    holdout = {"evaluated": False}
    if evaluate_holdout and len(hold):
        guard = HoldoutGuard()
        cfg_record = {"strategy": strategy_cls.__name__, "params": best, "tf": tf, "rth_only": rth_only}
        if guard.unlock(study, instrument, cfg_record):
            warm = bars_all[pd.DatetimeIndex(bars_all["tday"]) >= boundary - pd.Timedelta(days=120)]
            hres = Backtester(warm, inst, base_cfg, risk_free=rf).run(strategy_cls(**best))
            hr = hres.daily_returns[hres.daily_returns.index >= boundary]
            ht = hres.trades[hres.trades["tday"] >= boundary] if len(hres.trades) else hres.trades
            hsum = summarize(hr, ht, periods)
            h2 = Backtester(warm, inst, BacktestConfig(cost_multiplier=2.0), risk_free=rf).run(strategy_cls(**best))
            h2r = h2.daily_returns[h2.daily_returns.index >= boundary]
            holdout = {"evaluated": True, "boundary": str(boundary.date()), "summary": hsum,
                       "costs_x2_sharpe": sharpe(h2r, periods), "costs_x2_total_return": float(np.prod(1 + h2r) - 1),
                       "equity": _equity_points(hr), "yearly": yearly_table(hr, periods).reset_index().to_dict("records"),
                       "crises": crisis_performance(hr), "registry": guard.reg.get(f"{study}|{instrument}")}
            pd.DataFrame({"ret": hr}).to_parquet(STUDY_DIR / f"{study}__{instrument}__holdout_daily.parquet")
        else:
            holdout = {"evaluated": False, "refused": "holdout already used with a different configuration"}

    # ---------------- 6. verdict
    checks = {
        "wf_oos_sharpe_positive": bool(wf_sum.get("sharpe", 0) > 0),
        "wf_psr": bool(wf_sum.get("psr_0", 0) >= CRIT["wf_psr"]),
        "dsr": bool((dsr.get("dsr") or 0) >= CRIT["dsr"]),
        "pbo": bool(pbo.get("pbo") is not None and pbo["pbo"] < CRIT["pbo"]),
        "survives_costs_x2": bool((stress["costs_x2"]["sharpe"] or 0) > 0),
    }
    if holdout.get("evaluated"):
        hs = holdout["summary"]
        checks["holdout_positive"] = bool(hs.get("total_return", 0) > 0)
        checks["holdout_psr"] = bool(hs.get("psr_0", 0) >= CRIT["holdout_psr"])
    dev_ok = all(checks[k] for k in ("wf_oos_sharpe_positive", "wf_psr", "dsr", "survives_costs_x2")) and (
        checks["pbo"] or pbo.get("pbo") is None)
    if dev_ok and checks.get("holdout_positive") and checks.get("holdout_psr"):
        verdict = "ACCEPT"
    elif dev_ok:
        verdict = "CANDIDATE (development evidence only; holdout not confirming)"
    else:
        verdict = "REJECT"

    report = {
        "study": study, "instrument": instrument, "instrument_name": inst.name, "timeframe": tf,
        "rth_only": rth_only, "description": description, "strategy": strategy_cls.__name__,
        "generated": pd.Timestamp.now("UTC").isoformat(), "runtime_s": round(time.time() - t0, 1),
        "data": {"start": str(pd.DatetimeIndex(bars_all["tday"]).min().date()),
                 "end": str(pd.DatetimeIndex(bars_all["tday"]).max().date()),
                 "holdout_boundary": str(boundary.date()), "n_bars": int(len(bars_all)),
                 "vwap_proxy": not inst.has_volume},
        "cost_model": inst.cost.__dict__, "grid": grid, "n_trials": len(combos),
        "grid_results": grid_df.to_dict("records"), "selected_params": best, "selected_label": best_lab,
        "dev": {"summary": dev_sum, "yearly": yearly_table(res.daily_returns, periods).reset_index().to_dict("records"),
                "equity": _equity_points(res.daily_returns)},
        "walk_forward": {"summary": wf_sum, "selections": wf["selections"],
                         "equity": _equity_points(wf_r) if len(wf_r) else {}},
        "pbo": {k: v for k, v in pbo.items() if k != "logits"}, "pbo_logits": pbo.get("logits"),
        "dsr": dsr, "stress": stress, "robustness": robustness, "holdout": holdout,
        "checks": checks, "criteria": CRIT, "verdict": verdict, "reference": reference or {},
        "trades_sample": _trades_sample(trades),
        "trade_distribution": _trade_hist(trades),
    }
    out = STUDY_DIR / f"{study}__{instrument}.json"
    out.write_text(json.dumps(jsonable(_strip_arrays(report)), indent=1))
    R.to_parquet(STUDY_DIR / f"{study}__{instrument}__grid_daily.parquet")
    log.info("study %s %s -> %s (%.0fs)", study, instrument, verdict, time.time() - t0)
    return report


def _strip_arrays(rep: dict) -> dict:
    """Convert histogram tuples to plain lists for JSON."""
    rob = rep.get("robustness", {})
    for k in ("mc_trades", "mc_block_bootstrap"):
        d = rob.get(k)
        if not d:
            continue
        for hk in ("hist_final", "sharpe_hist"):
            if hk in d and isinstance(d[hk], tuple):
                cnt, edges = d[hk]
                d[hk] = {"counts": cnt.tolist(), "edges": edges.tolist()}
    return rep


def _trades_sample(trades: pd.DataFrame, n: int = 400) -> list:
    if trades is None or len(trades) == 0:
        return []
    cols = ["entry_time", "exit_time", "side", "entry_price", "exit_price", "pnl", "ret_notional", "mfe", "mae",
            "bars_held", "exit_reason", "tag"]
    t = trades[[c for c in cols if c in trades]].tail(n).copy()
    t["entry_time"] = t["entry_time"].astype(str)
    t["exit_time"] = t["exit_time"].astype(str)
    return t.to_dict("records")


def _trade_hist(trades: pd.DataFrame) -> dict:
    if trades is None or len(trades) < 5:
        return {}
    r = trades["ret_notional"].to_numpy(float) * 1e4
    lo, hi = np.quantile(r, [0.005, 0.995])
    cnt, edges = np.histogram(np.clip(r, lo, hi), bins=60)
    return {"unit": "bps", "counts": cnt.tolist(), "edges": edges.tolist(),
            "mfe_bps": (trades["mfe"] * 1e4).round(2).tolist()[-2000:],
            "mae_bps": (trades["mae"] * 1e4).round(2).tolist()[-2000:],
            "ret_bps": np.round(r, 2).tolist()[-2000:],
            "ret_equity_bps": (trades["ret_equity"] * 1e4).round(2).tolist()[-2000:] if "ret_equity" in trades else None}


# =========================================================================== vectorised daily studies
def run_vector_study(study: str, fn, grid: dict, label: str, periods: int | None = None, base_params: dict | None = None,
                     n_mc: int = 10_000, description: str = "", evaluate_holdout: bool = True,
                     reference: dict | None = None) -> dict:
    """Same validation protocol as ``run_study`` for vectorised daily strategies.
    ``fn(params, start=None, end=None, cost_mult=1.0) -> {"returns": Series, "trades": DataFrame}``."""
    from .validation import holdout_boundary

    t0 = time.time()
    base_params = base_params or {}
    combos = [{**base_params, **p} for p in param_grid(grid)]
    varying = [k for k in grid if len(grid[k]) > 1]
    labels = [_label(p, varying) for p in combos]
    probe = fn(combos[0])["returns"].dropna()
    boundary = holdout_boundary(probe.index)
    outs = [fn(p, end=boundary) for p in combos]
    R = pd.DataFrame({lab: o["returns"] for lab, o in zip(labels, outs)}).fillna(0.0)
    R = R[R.index < boundary]
    # annualisation: observed rows per year of each series unless given (TSMOM mixes 5- and 7-day calendars)
    ppy = (lambda s: periods) if periods is not None else (lambda s: rows_per_year(s.index))
    periods_dev = ppy(R)
    grid_df = pd.DataFrame([{"label": lab, **{k: p[k] for k in varying}, "sharpe": sharpe(R[lab], periods_dev),
                             "total_return": float(np.prod(1 + R[lab]) - 1),
                             "n_trades": int(len(o["trades"]))} for lab, p, o in zip(labels, combos, outs)])
    wins = walk_forward_windows(R.index, 756, 252)
    if len(R.columns) > 1:
        wf = walk_forward(R, wins)
    else:
        wf = {"oos_returns": R.iloc[:, 0][R.index >= wins[0].test_start] if wins else R.iloc[:, 0], "selections": []}
    wf_r = wf["oos_returns"]
    wf_sum = summarize(wf_r, None, ppy(wf_r)) if len(wf_r) > 20 else {}
    pbo = pbo_cscv(R.to_numpy(), S=16) if R.shape[1] >= 4 else {"pbo": None, "note": "grid too small"}
    best_lab = grid_df.sort_values("sharpe", ascending=False).iloc[0]["label"]
    best = combos[labels.index(best_lab)]
    trial_sr = [x / math.sqrt(periods_dev) for x in grid_df["sharpe"]]
    dsr = deflated_sharpe(R[best_lab], n_trials=len(combos), trial_sharpes=trial_sr if len(combos) > 1 else None)
    dev_r = R[best_lab]
    dev_sum = summarize(dev_r, None, periods_dev)
    stress = {}
    for nm, cm in (("base", 1.0), ("costs_x2", 2.0), ("costs_x3", 3.0)):
        rr = fn(best, end=boundary, cost_mult=cm)["returns"]
        rr = rr[rr.index < boundary]
        stress[nm] = {"sharpe": sharpe(rr, periods_dev), "total_return": float(np.prod(1 + rr.fillna(0)) - 1)}
    robustness = {"mc_block_bootstrap": mc_block_bootstrap_returns(dev_r, n_sims=n_mc, periods=periods_dev),
                  "crises_dev": crisis_performance(dev_r)}
    holdout = {"evaluated": False}
    if evaluate_holdout:
        guard = HoldoutGuard()
        if guard.unlock(study, label, {"fn": fn.__name__, "params": best}):
            hr = fn(best, start=boundary)["returns"]
            hr = hr[hr.index >= boundary]
            h2 = fn(best, start=boundary, cost_mult=2.0)["returns"]
            h2 = h2[h2.index >= boundary]
            periods_ho = ppy(hr)
            holdout = {"evaluated": True, "boundary": str(boundary.date()), "summary": summarize(hr, None, periods_ho),
                       "costs_x2_sharpe": sharpe(h2, periods_ho), "equity": _equity_points(hr),
                       "yearly": yearly_table(hr, periods_ho).reset_index().to_dict("records"),
                       "crises": crisis_performance(hr), "periods_per_year": periods_ho}
        else:
            holdout = {"evaluated": False, "refused": True}
    checks = {
        "wf_oos_sharpe_positive": bool(wf_sum.get("sharpe", 0) > 0),
        "wf_psr": bool(wf_sum.get("psr_0", 0) >= CRIT["wf_psr"]),
        "dsr": bool((dsr.get("dsr") or 0) >= CRIT["dsr"]),
        "pbo": bool(pbo.get("pbo") is not None and pbo["pbo"] < CRIT["pbo"]),
        "survives_costs_x2": bool((stress["costs_x2"]["sharpe"] or 0) > 0),
    }
    if holdout.get("evaluated"):
        checks["holdout_positive"] = bool(holdout["summary"].get("total_return", 0) > 0)
        checks["holdout_psr"] = bool(holdout["summary"].get("psr_0", 0) >= CRIT["holdout_psr"])
    dev_ok = all(checks[k] for k in ("wf_oos_sharpe_positive", "wf_psr", "dsr", "survives_costs_x2")) and (
        checks["pbo"] or pbo.get("pbo") is None)
    verdict = ("ACCEPT" if dev_ok and checks.get("holdout_positive") and checks.get("holdout_psr")
               else "CANDIDATE (development evidence only; holdout not confirming)" if dev_ok else "REJECT")
    report = {"study": study, "instrument": label, "instrument_name": label, "timeframe": "1d", "description": description,
              "strategy": fn.__name__, "generated": pd.Timestamp.now("UTC").isoformat(),
              "runtime_s": round(time.time() - t0, 1),
              "data": {"start": str(probe.index.min().date()), "end": str(probe.index.max().date()),
                       "holdout_boundary": str(boundary.date())},
              "grid": grid, "n_trials": len(combos), "grid_results": grid_df.to_dict("records"),
              "selected_params": best, "selected_label": best_lab,
              "periods_per_year": {"dev": periods_dev, "walk_forward": ppy(wf_r) if len(wf_r) else None},
              "dev": {"summary": dev_sum, "yearly": yearly_table(dev_r, periods_dev).reset_index().to_dict("records"),
                      "equity": _equity_points(dev_r)},
              "walk_forward": {"summary": wf_sum, "selections": wf["selections"],
                               "equity": _equity_points(wf_r) if len(wf_r) else {}},
              "pbo": {k: v for k, v in pbo.items() if k != "logits"}, "pbo_logits": pbo.get("logits"), "dsr": dsr,
              "stress": stress, "robustness": robustness, "holdout": holdout, "checks": checks, "criteria": CRIT,
              "verdict": verdict, "reference": reference or {}}
    out = STUDY_DIR / f"{study}__{label}.json"
    out.write_text(json.dumps(jsonable(_strip_arrays(report)), indent=1))
    R.to_parquet(STUDY_DIR / f"{study}__{label}__grid_daily.parquet")
    log.info("vector study %s %s -> %s", study, label, verdict)
    return report
