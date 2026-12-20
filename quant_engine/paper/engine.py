"""Paper-trading engine (portfolio level) with risk management, kill switch and journal.

Live market data feeds (Alpaca / exchange APIs) are not reachable from the
research environment, so the engine runs in *replay* mode: it streams the most
recent stored 1-minute history bar by bar, exactly as a live loop would, and
routes orders to the local paper broker. With Alpaca paper credentials and
network access, ``AlpacaPaperBroker`` can be used for supported symbols.

Only frozen configurations from completed studies are traded (no re-fitting on
paper results). The base currency is EUR: USD-quoted instruments are converted
with the daily EUR/USD rate.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from ..backtest.engine import PositionState
from ..backtest.study import STUDY_DIR
from ..config import RESULTS_DIR
from ..data.instruments import INSTRUMENTS, get_instrument
from ..data.store import load_bars, yahoo_daily
from ..research.catalog import EVENT_STUDIES
from .broker import LocalPaperBroker
from .risk import RiskLimits, RiskManager

log = logging.getLogger(__name__)
PAPER_DIR = RESULTS_DIR / "paper"
PAPER_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class LiveSpec:
    key: str
    study: str
    instrument: str
    tf: str
    rth_only: bool
    cls: object
    params: dict
    weight: float
    verdict: str


def eligible_specs(include_candidates: bool = True) -> list[LiveSpec]:
    out = []
    for spec in EVENT_STUDIES:
        p = STUDY_DIR / f"{spec.study}__{spec.instrument}.json"
        if not p.exists():
            continue
        rep = json.loads(p.read_text())
        v = rep.get("verdict", "")
        if v.startswith("ACCEPT") or (include_candidates and v.startswith("CANDIDATE")):
            out.append(LiveSpec(f"{spec.study}:{spec.instrument}", spec.study, spec.instrument, spec.tf, spec.rth_only,
                                spec.cls, rep["selected_params"], 1.0, v))
    if out:
        w = 1.0 / len(out)
        for s in out:
            s.weight = w
    return out


def specs_from_keys(keys: list[str]) -> list[LiveSpec]:
    """Explicitly selected study configurations (any verdict) - used for *mechanics tests* of the paper
    loop. Results of such runs are flagged as not validated."""
    out = []
    for spec in EVENT_STUDIES:
        key = f"{spec.study}:{spec.instrument}"
        p = STUDY_DIR / f"{spec.study}__{spec.instrument}.json"
        if key in keys and p.exists():
            rep = json.loads(p.read_text())
            out.append(LiveSpec(key, spec.study, spec.instrument, spec.tf, spec.rth_only, spec.cls,
                                rep["selected_params"], 1.0, rep.get("verdict", "")))
    for s in out:
        s.weight = 1.0 / len(out)
    return out


KILL_FILE = PAPER_DIR / "KILL_SWITCH"


def kill_switch_active() -> str | None:
    return KILL_FILE.read_text() if KILL_FILE.exists() else None


def set_kill_switch(reason: str = "manual"):
    KILL_FILE.write_text(f"{pd.Timestamp.now("UTC").isoformat()} {reason}")


def reset_kill_switch():
    KILL_FILE.unlink(missing_ok=True)


def _eurusd() -> pd.Series:
    try:
        s = yahoo_daily("EURUSD=X")["close"]
        return s.asfreq("D").ffill()
    except Exception:
        return pd.Series(dtype=float)


def run_paper_replay(days: int = 60, specs: list[LiveSpec] | None = None, capital_eur: float = 10_000.0,
                     limits: RiskLimits | None = None, warmup_days: int = 60, mechanics_test: bool = False) -> dict:
    killed = kill_switch_active()
    if killed:
        status = {"mode": "halted", "message": f"Kill switch active ({killed}). Reset it before running.",
                  "capital_eur": capital_eur, "n_strategies": 0, "strategies": []}
        (PAPER_DIR / "status.json").write_text(json.dumps(status, indent=1, default=str))
        return status
    specs = specs if specs is not None else eligible_specs()
    limits = limits or RiskLimits()
    status = {"mode": "replay", "capital_eur": capital_eur, "n_strategies": len(specs), "days": days,
              "mechanics_test": mechanics_test, "limits": limits.__dict__,
              "generated": pd.Timestamp.now("UTC").isoformat(),
              "strategies": [{"key": s.key, "verdict": s.verdict, "params": s.params, "weight": s.weight} for s in specs]}
    if mechanics_test:
        status["warning"] = ("MECHANICS TEST: explicitly selected configurations that did NOT pass validation. "
                             "Results demonstrate the paper loop, not an edge.")
    if not specs:
        status["message"] = ("No strategy passed the validation protocol (ACCEPT/CANDIDATE). The paper portfolio stays "
                             "flat - by design, nothing without a statistically supported edge is traded.")
        (PAPER_DIR / "status.json").write_text(json.dumps(status, indent=1, default=str))
        return status
    eurusd = _eurusd()
    broker = LocalPaperBroker(capital_eur, "EUR")
    risk = RiskManager(limits, capital_eur)
    feeds = []
    for s in specs:
        full = load_bars(s.instrument, s.tf, rth_only=s.rth_only)
        end = full.index.max()
        start = end - pd.Timedelta(days=days + warmup_days)
        b = full[full.index >= start]
        strat = s.cls(**s.params)
        strat.prepare(b)
        trade_from = end - pd.Timedelta(days=days)
        feeds.append({"spec": s, "bars": b, "strat": strat, "mask": strat.decision_mask(),
                      "state": PositionState(), "pending": None, "i0": int(np.searchsorted(b.index, trade_from)),
                      "sess": pd.factorize(pd.DatetimeIndex(b["tday"]))[0]})
    # merged timeline over the trading window
    timeline = sorted(set().union(*[set(f["bars"].index[f["i0"]:]) for f in feeds]))
    pos_idx = {id(f): {t: i for i, t in enumerate(f["bars"].index)} for f in feeds}
    eq_curve, journal = [], []

    def fx(sym: str, ts) -> float:
        inst = get_instrument(sym)
        if inst.symbol == "DAX40" or eurusd.empty:
            return 1.0
        v = eurusd.asof(pd.Timestamp(ts).tz_localize(None).normalize())
        return 1.0 / v if v and np.isfinite(v) else 1.0

    def equity_eur(ts) -> float:
        # broker cash is kept in EUR; positions valued in quote ccy -> EUR
        val = broker.acct.cash
        for key, q in broker.acct.positions.items():
            sym = key.split("|")[1]
            val += q * broker.last.get(key, 0.0) * fx(sym, ts)
        return val

    def order(f, i, target_lev, price, ts, reason):
        s, st = f["spec"], f["state"]
        key = f"{s.key}|{s.instrument}"
        eq = equity_eur(ts)
        conv = fx(s.instrument, ts)
        tgt_notional_eur = target_lev * s.weight * eq
        gross_other = sum(abs(q * broker.last.get(k, 0) * fx(k.split("|")[1], ts))
                          for k, q in broker.acct.positions.items() if k != key)
        ok, notional, why = risk.check_order(key, tgt_notional_eur, eq, gross_other)
        if not ok:
            journal.append({"ts": str(ts), "strategy": s.key, "event": "REJECTED", "reason": why})
            return
        tgt_qty = notional / conv / price if price > 0 else 0.0
        dq = tgt_qty - broker.position(key)
        if abs(dq) < 1e-12:
            return
        # broker works in quote currency: convert fill cash flow to EUR
        cash_before = broker.acct.cash
        fill = broker.submit(key, dq, price, ts, reason)
        flow = broker.acct.cash - cash_before
        broker.acct.cash = cash_before + flow * conv
        risk.state.orders_today += 1
        st.qty = broker.position(key)
        if st.qty == 0:
            st.entry_index, st.stop, st.take_profit = -1, np.nan, np.nan
        elif st.entry_index < 0 or np.sign(st.qty) != np.sign(st.qty - dq):
            st.entry_index, st.entry_price = i, fill.price
            st.high_since_entry, st.low_since_entry = f["bars"]["high"].iloc[i], f["bars"]["low"].iloc[i]
        journal.append({"ts": str(ts), "strategy": s.key, "event": "FILL", "qty": dq, "price": fill.price,
                        "commission_quote_ccy": fill.commission, "reason": reason, "why": why})

    halted_all = False
    for ts in timeline:
        day = str(pd.Timestamp(ts).date())
        risk.on_new_day(day, equity_eur(ts))
        for f in feeds:
            i = pos_idx[id(f)].get(ts)
            if i is None:
                continue
            b, st, strat, s = f["bars"], f["state"], f["strat"], f["spec"]
            key = f"{s.key}|{s.instrument}"
            o, h, l, c = (float(b["open"].iloc[i]), float(b["high"].iloc[i]), float(b["low"].iloc[i]),
                          float(b["close"].iloc[i]))
            broker.mark(key, o)
            if f["pending"] is not None and not halted_all:
                act, di = f["pending"]
                f["pending"] = None
                if not (strat.intraday and f["sess"][i] != f["sess"][di]):
                    if act.target is not None:
                        order(f, i, act.target, o, ts, act.tag or "signal")
                    if st.qty != 0:
                        st.stop = act.stop if act.stop is not None else st.stop
                        st.take_profit = act.take_profit if act.take_profit is not None else st.take_profit
            if st.qty != 0:
                st.high_since_entry = max(st.high_since_entry, h)
                st.low_since_entry = min(st.low_since_entry, l)
                if st.qty > 0 and np.isfinite(st.stop) and l <= st.stop:
                    order(f, i, 0.0, min(st.stop, o), ts, "stop")
                elif st.qty < 0 and np.isfinite(st.stop) and h >= st.stop:
                    order(f, i, 0.0, max(st.stop, o), ts, "stop")
                elif st.qty > 0 and np.isfinite(st.take_profit) and h >= st.take_profit:
                    order(f, i, 0.0, st.take_profit, ts, "target")
                elif st.qty < 0 and np.isfinite(st.take_profit) and l <= st.take_profit:
                    order(f, i, 0.0, st.take_profit, ts, "target")
            broker.mark(key, c)
            last_of_sess = (i == len(b) - 1) or (f["sess"][i + 1] != f["sess"][i])
            if last_of_sess and strat.intraday and st.qty != 0:
                order(f, i, 0.0, c, ts, "session_close")
            if not halted_all and not risk.state.halted_today and (
                    f["mask"][i] or (strat.every_bar_in_position and st.qty != 0)):
                st.equity = equity_eur(ts)
                act = strat.on_bar(i, st)
                if act is not None:
                    if act.target is None:
                        if st.qty != 0:
                            st.stop = act.stop if act.stop is not None else st.stop
                            st.take_profit = act.take_profit if act.take_profit is not None else st.take_profit
                    elif i + 1 < len(b):
                        f["pending"] = (act, i)
        eq = equity_eur(ts)
        for a in risk.update_equity(eq, ts):
            if a == "flatten":
                for f in feeds:
                    if f["state"].qty != 0:
                        i = pos_idx[id(f)].get(ts, len(f["bars"]) - 1)
                        key = f"{f['spec'].key}|{f['spec'].instrument}"
                        order(f, i, 0.0, broker.last.get(key, 0.0), ts, "risk_flatten")
                    f["pending"] = None
            if a == "kill":
                halted_all = True
                set_kill_switch(f"risk manager: {risk.state.kill_reason} at {ts}")
        eq_curve.append((ts, eq))
    eq = pd.Series([e for _, e in eq_curve], index=[t for t, _ in eq_curve])
    daily = eq.groupby(pd.DatetimeIndex(eq.index).date).last()
    fills = [j for j in journal if j["event"] == "FILL"]
    status.update({
        "start": str(eq.index.min()), "end": str(eq.index.max()), "final_equity_eur": float(eq.iloc[-1]),
        "return": float(eq.iloc[-1] / capital_eur - 1), "max_drawdown": float((eq / eq.cummax() - 1).min()),
        "n_fills": len(fills), "risk": risk.snapshot(),
        "equity": {"t": [str(x) for x in daily.index], "v": daily.round(2).tolist()},
        "positions": broker.acct.positions, "journal_tail": journal[-300:],
        "note": "Replay of the most recent stored data through the live paper loop (no live feed reachable).",
    })
    (PAPER_DIR / "status.json").write_text(json.dumps(status, indent=1, default=str))
    _write_journal(journal, eq_curve)
    return {k: v for k, v in status.items() if k not in ("journal_tail", "equity")}


def _write_journal(journal: list, eq_curve: list):
    con = duckdb.connect(str(PAPER_DIR / "journal.duckdb"))
    if journal:
        j = pd.DataFrame(journal)
        con.execute("CREATE OR REPLACE TABLE journal AS SELECT * FROM j")
    e = pd.DataFrame(eq_curve, columns=["ts", "equity_eur"])
    con.execute("CREATE OR REPLACE TABLE equity AS SELECT * FROM e")
    con.close()
