"""FastAPI backend serving research artefacts (results/) and market data (DuckDB over Parquet).

Every number served comes from files produced by the research pipeline or from
the stored market data - nothing is generated for display purposes.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..config import BARS_DIR, RESULTS_DIR, ROOT
from ..data.instruments import INSTRUMENTS

app = FastAPI(title="QUANT ENGINE API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
DIST = ROOT / "dashboard" / "dist"
DOCS = ROOT / "docs"


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, (np.floating,)):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def _json(path: Path):
    if not path.exists():
        raise HTTPException(404, f"{path.name} not found - run the research pipeline first")
    return _clean(json.loads(path.read_text()))


def _sym(symbol: str) -> str:
    s = symbol.upper()
    if s not in INSTRUMENTS:
        raise HTTPException(404, f"unknown instrument {symbol}")
    return s


@app.get("/api/health")
def health():
    return {"status": "ok", "paper_only": True}


@app.get("/api/instruments")
def instruments():
    out = []
    for s, inst in INSTRUMENTS.items():
        q = BARS_DIR / f"{s}_1m.quality.json"
        out.append({"symbol": s, "name": inst.name, "asset_class": inst.asset_class, "source": inst.source,
                    "session_tz": inst.session_tz, "rth": inst.rth, "notes": inst.notes,
                    "cost": inst.cost.__dict__, "quality": json.loads(q.read_text()) if q.exists() else None})
    return _clean(out)


@app.get("/api/overview")
def overview():
    idx = json.loads((RESULTS_DIR / "index.json").read_text()) if (RESULTS_DIR / "index.json").exists() else {"studies": []}
    verdicts = pd.Series([s["verdict"].split(" ")[0] for s in idx["studies"]]).value_counts().to_dict() if idx["studies"] else {}
    paper = json.loads((RESULTS_DIR / "paper" / "status.json").read_text()) if (RESULTS_DIR / "paper" / "status.json").exists() else None
    scan = {}
    for p in (RESULTS_DIR / "scanner").glob("*_summary.json"):
        d = json.loads(p.read_text())
        scan[d["symbol"]] = {k: d[k] for k in ("n_tests", "n_bh_significant_disc", "n_validated")}
    ml = {}
    for p in (RESULTS_DIR / "ml").glob("*.json"):
        d = json.loads(p.read_text())
        ml[d["symbol"]] = {"best": d["best_by_logloss"], "adds_value": d["any_model_adds_value"]}
    reg = _json(RESULTS_DIR / "holdout_registry.json") if (RESULTS_DIR / "holdout_registry.json").exists() else {}
    return _clean({"n_studies": len(idx["studies"]), "verdicts": verdicts, "studies": idx["studies"],
                   "paper": {k: paper.get(k) for k in ("final_equity_eur", "return", "max_drawdown", "n_strategies",
                                                       "message", "capital_eur", "start", "end")} if paper else None,
                   "scanner": scan, "ml": ml, "holdout_registry": reg, "generated": idx.get("generated")})


@app.get("/api/studies")
def studies():
    return _json(RESULTS_DIR / "index.json")


@app.get("/api/studies/{name}")
def study(name: str):
    p = RESULTS_DIR / "studies" / f"{name}.json"
    if ".." in name:
        raise HTTPException(400)
    return _json(p)


@app.get("/api/scanner/{symbol}")
def scanner(symbol: str, validated_only: bool = False, horizon: int | None = None, limit: int = 300,
            features: str | None = None):
    s = _sym(symbol)
    p = RESULTS_DIR / "scanner" / f"{s}_scan.parquet"
    if not p.exists():
        raise HTTPException(404, "scanner not run")
    con = duckdb.connect()
    q = f"SELECT * FROM read_parquet('{p.as_posix()}') WHERE 1=1"
    params = []
    if validated_only:
        q += " AND validated"
    if horizon:
        q += " AND horizon = ?"
        params.append(horizon)
    if features:
        q += " AND features = ?"
        params.append(features)
    q += " ORDER BY p_disc ASC LIMIT ?"
    params.append(int(limit))
    df = con.execute(q, params).df()
    summ = json.loads((RESULTS_DIR / "scanner" / f"{s}_summary.json").read_text())
    summ.pop("thresholds", None)
    return _clean({"summary": summ, "rows": df.replace({np.nan: None}).to_dict("records")})


@app.get("/api/heatmap/{symbol}")
def heatmap(symbol: str, features: str = "hour&weekday", horizon: int = 60, metric: str = "p_up_disc"):
    """Probability heatmap for a 2-feature condition family from the scanner table."""
    s = _sym(symbol)
    p = RESULTS_DIR / "scanner" / f"{s}_scan.parquet"
    if not p.exists():
        raise HTTPException(404, "scanner not run")
    df = pd.read_parquet(p)
    d = df[(df["features"] == features) & (df["horizon"] == horizon)].copy()
    if d.empty:
        raise HTTPException(404, "no such feature pair")
    d[["a", "b"]] = d["levels"].str.split("&", expand=True)
    piv = d.pivot_table(index="a", columns="b", values=metric, aggfunc="first")
    sig = d.pivot_table(index="a", columns="b", values="p_adj_bh", aggfunc="first")

    def keyf(v):
        try:
            return (0, float(v))
        except ValueError:
            return (1, {"L": 0, "M": 1, "H": 2}.get(v, 3), v)
    rows = sorted(piv.index, key=keyf)
    cols = sorted(piv.columns, key=keyf)
    piv = piv.reindex(index=rows, columns=cols)
    sig = sig.reindex(index=rows, columns=cols)
    fam = sorted(df["features"].unique().tolist())
    return _clean({"features": features, "horizon": horizon, "metric": metric, "rows": rows, "cols": cols,
                   "z": piv.to_numpy().tolist(), "p_bh": sig.to_numpy().tolist(), "families": fam})


@app.get("/api/seasonality/{symbol}")
def seasonality(symbol: str):
    return _json(RESULTS_DIR / "seasonality" / f"{_sym(symbol)}.json")


@app.get("/api/analytics/{symbol}")
def analytics(symbol: str):
    return _json(RESULTS_DIR / "analytics" / f"{_sym(symbol)}.json")


@app.get("/api/hypotheses/{symbol}")
def hypotheses(symbol: str):
    return _json(RESULTS_DIR / "hypotheses" / f"{_sym(symbol)}.json")


@app.get("/api/ml")
def ml_all():
    return _clean([json.loads(p.read_text()) for p in sorted((RESULTS_DIR / "ml").glob("*.json"))])


@app.get("/api/regimes")
def regimes():
    return _json(RESULTS_DIR / "regimes.json")


@app.get("/api/paper/status")
def paper_status():
    p = RESULTS_DIR / "paper" / "status.json"
    if not p.exists():
        return {"mode": "not started"}
    return _clean(json.loads(p.read_text()))


@app.post("/api/paper/run")
def paper_run(days: int = Query(30, ge=1, le=365), capital_eur: float = Query(10_000.0, gt=0),
              daily_loss_limit: float = Query(0.02, gt=0, le=0.5), max_drawdown_kill: float = Query(0.10, gt=0, le=0.9),
              max_gross_leverage: float = Query(2.0, gt=0, le=10), mechanics_keys: str | None = None):
    """Run the paper loop. Default: only validated (ACCEPT/CANDIDATE) studies. `mechanics_keys`
    (comma separated study:instrument) runs explicitly chosen configurations flagged as a mechanics test."""
    from ..paper.engine import run_paper_replay, specs_from_keys
    from ..paper.risk import RiskLimits

    limits = RiskLimits(max_gross_leverage=max_gross_leverage, daily_loss_limit=daily_loss_limit,
                        max_drawdown_kill=max_drawdown_kill)
    specs = specs_from_keys(mechanics_keys.split(",")) if mechanics_keys else None
    if mechanics_keys and not specs:
        raise HTTPException(404, "no completed study matches the selected keys")
    return _clean(run_paper_replay(days=days, specs=specs, capital_eur=capital_eur, limits=limits,
                                   mechanics_test=bool(mechanics_keys)))


@app.get("/api/paper/kill")
def paper_kill_state():
    from ..paper.engine import kill_switch_active

    k = kill_switch_active()
    return {"active": bool(k), "detail": k}


@app.post("/api/paper/kill")
def paper_kill(reason: str = "manual kill switch (dashboard)"):
    from ..paper.engine import set_kill_switch

    set_kill_switch(reason)
    p = RESULTS_DIR / "paper" / "status.json"
    st = json.loads(p.read_text()) if p.exists() else {}
    st["positions"] = {}
    st["mode"] = "halted"
    st["message"] = f"Kill switch: {reason}. All paper positions flattened; no new orders until reset."
    p.write_text(json.dumps(st, indent=1))
    return {"active": True}


@app.delete("/api/paper/kill")
def paper_kill_reset():
    from ..paper.engine import reset_kill_switch

    reset_kill_switch()
    return {"active": False}


@app.get("/api/paper/forward")
def paper_forward():
    from ..paper.forward import load_status

    st = load_status()
    if st is None:
        raise HTTPException(404, "no forward test registered - run `python -m quant_engine forward`")
    return _clean(st)


@app.post("/api/paper/forward/update")
def paper_forward_update():
    from ..paper.forward import update

    return _clean(update(refresh_data=False))


@app.get("/api/paper/brokers")
def paper_brokers():
    from ..paper.broker import available_brokers

    return available_brokers()


@app.get("/api/bars/{symbol}")
def bars(symbol: str, tf: str = "1h", start: str | None = None, end: str | None = None, limit: int = 5000):
    """OHLC bars aggregated in DuckDB directly from the Parquet store."""
    s = _sym(symbol)
    p = BARS_DIR / f"{s}_1m.parquet"
    minutes = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}.get(tf)
    if minutes is None:
        raise HTTPException(400, "tf")
    con = duckdb.connect()
    where, params = [], []
    if start:
        where.append("ts >= ?::TIMESTAMPTZ")
        params.append(start)
    if end:
        where.append("ts < ?::TIMESTAMPTZ")
        params.append(end)
    w = ("WHERE " + " AND ".join(where)) if where else ""
    q = f"""
      SELECT time_bucket(INTERVAL '{minutes} minutes', ts) AS t,
             arg_min(open, ts) AS open, max(high) AS high, min(low) AS low, arg_max(close, ts) AS close,
             sum(volume) AS volume
      FROM read_parquet('{p.as_posix()}') {w}
      GROUP BY 1 ORDER BY 1 DESC LIMIT {int(limit)}"""
    df = con.execute(q, params).df().sort_values("t")
    return _clean({"symbol": s, "tf": tf, "t": df["t"].astype(str).tolist(), "open": df["open"].tolist(),
                   "high": df["high"].tolist(), "low": df["low"].tolist(), "close": df["close"].tolist()})


@lru_cache(maxsize=1)
def _market_scan_cached(key: str):
    from ..features.indicators import atr, efficiency_ratio

    rows = []
    for s in INSTRUMENTS:
        p = BARS_DIR / f"{s}_1m.parquet"
        if not p.exists():
            continue
        con = duckdb.connect()
        df = con.execute(f"""SELECT time_bucket(INTERVAL '60 minutes', ts) AS t, arg_min(open, ts) o, max(high) h,
                             min(low) l, arg_max(close, ts) c FROM read_parquet('{p.as_posix()}')
                             WHERE ts >= (SELECT max(ts) FROM read_parquet('{p.as_posix()}')) - INTERVAL 120 DAY
                             GROUP BY 1 ORDER BY 1""").df()
        c = df["c"]
        lr = np.log(c).diff()
        a = atr(df["h"], df["l"], c, 14)
        rv = lr.rolling(24).std()
        rows.append({"symbol": s, "last_time": str(df["t"].iloc[-1]), "last": float(c.iloc[-1]),
                     "ret_24h": float(c.iloc[-1] / c.iloc[-25] - 1), "ret_5d": float(c.iloc[-1] / c.iloc[-121] - 1),
                     "mom_atr_24": float((c.iloc[-1] - c.iloc[-25]) / a.iloc[-1]),
                     "trend_er_48": float(efficiency_ratio(c, 48).iloc[-1]),
                     "rv_pct": float(rv.rank(pct=True).iloc[-1]),
                     "atr_pct_of_price": float(a.iloc[-1] / c.iloc[-1])})
    return rows


@app.get("/api/market_scanner")
def market_scanner():
    """Current state per instrument computed from the latest stored bars (data ends where the free
    sources end; timestamps are shown)."""
    key = ",".join(str((BARS_DIR / f"{s}_1m.parquet").stat().st_mtime) for s in INSTRUMENTS
                   if (BARS_DIR / f"{s}_1m.parquet").exists())
    return _clean(_market_scan_cached(key))


@app.get("/api/literature")
def literature():
    return _json(DOCS / "literature.json")


@app.get("/api/docs/{name}")
def docs(name: str):
    allowed = {"research_log": "RESEARCH_LOG.md", "roadmap": "ROADMAP.md", "methodology": "METHODOLOGY.md",
               "cost_model": "COST_MODEL.md", "literature": "LITERATURE.md", "results": "RESULTS.md",
               "readme": "../README.md"}
    if name not in allowed:
        raise HTTPException(404)
    p = (DOCS / allowed[name]).resolve()
    if not p.exists():
        raise HTTPException(404)
    return {"name": name, "markdown": p.read_text()}


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "unknown API endpoint")
        root = DIST.resolve()
        f = (root / path).resolve()
        # only serve files inside dashboard/dist (no path traversal)
        if path and f.is_relative_to(root) and f.is_file():
            return FileResponse(f)
        return FileResponse(root / "index.html")
