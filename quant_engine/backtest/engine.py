"""Event-driven bar backtester.

Timing model (no look-ahead by construction):

* A strategy is consulted *after the close* of a decision bar ``i`` and may only
  use information available at that close.
* Orders execute at the *open* of bar ``i + 1 + latency_bars``.
* Protective stops / take-profits are evaluated intrabar from the bar after the
  decision (including the entry bar itself, after the open fill). If a bar
  gaps through a stop, the fill is at the (worse) open. If stop and target are
  both touched in the same bar, the stop is assumed to fill first.
* Intraday strategies are flattened at the close of the last bar of a session
  (market-on-close); entries that would execute in a new session are cancelled.

Costs: spread (time-of-day dependent), slippage, commission, overnight
financing. Liquidity: if volume is known, fills are capped at
``max_participation * bar volume``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..data.instruments import CostSpec, Instrument


# --------------------------------------------------------------------------- API
@dataclass
class Action:
    target: float | None = None  # signed exposure as multiple of equity; None = unchanged
    stop: float | None = None  # protective stop price; np.nan clears
    take_profit: float | None = None  # np.nan clears
    tag: str = ""


@dataclass
class PositionState:
    qty: float = 0.0
    entry_price: float = np.nan
    entry_index: int = -1
    stop: float = np.nan
    take_profit: float = np.nan
    equity: float = 0.0
    high_since_entry: float = np.nan
    low_since_entry: float = np.nan

    @property
    def side(self) -> int:
        return int(np.sign(self.qty))


class Strategy(ABC):
    """Base class. Subclasses compute causal features in ``prepare`` and decide in ``on_bar``."""

    name: str = "strategy"
    intraday: bool = True  # flatten at session end, no overnight entries
    every_bar_in_position: bool = False  # call on_bar on every bar while a position is open

    def __init__(self, **params):
        self.params = params

    @abstractmethod
    def prepare(self, bars: pd.DataFrame) -> None: ...

    @abstractmethod
    def decision_mask(self) -> np.ndarray: ...

    @abstractmethod
    def on_bar(self, i: int, state: PositionState) -> Action | None: ...

    def describe(self) -> dict:
        return {"name": self.name, **self.params}


@dataclass
class BacktestConfig:
    initial_equity: float = 10_000.0
    latency_bars: int = 0
    cost_multiplier: float = 1.0
    extra_slippage_bps: float = 0.0
    max_participation: float = 0.05
    financing: bool = True


@dataclass
class BacktestResult:
    trades: pd.DataFrame
    daily: pd.DataFrame  # columns: equity, ret, exposure
    equity_bar: pd.Series
    config: BacktestConfig
    strategy: dict
    instrument: str
    n_bars: int
    meta: dict = field(default_factory=dict)

    @property
    def daily_returns(self) -> pd.Series:
        return self.daily["ret"]


# --------------------------------------------------------------------------- engine
class Backtester:
    def __init__(self, bars: pd.DataFrame, instrument: Instrument, config: BacktestConfig | None = None,
                 risk_free: pd.Series | None = None):
        self.bars = bars
        self.inst = instrument
        self.cfg = config or BacktestConfig()
        cost = instrument.cost.scaled(self.cfg.cost_multiplier)
        if self.cfg.extra_slippage_bps:
            cost = cost.with_extra_slippage(self.cfg.extra_slippage_bps)
        self.cost: CostSpec = cost
        self.o = bars["open"].to_numpy(float)
        self.h = bars["high"].to_numpy(float)
        self.l = bars["low"].to_numpy(float)
        self.c = bars["close"].to_numpy(float)
        v = bars["volume"].to_numpy(float) if "volume" in bars else np.full(len(bars), np.nan)
        self.v = v
        self.has_volume = instrument.has_volume and np.isfinite(v).any()
        tday = pd.DatetimeIndex(bars["tday"])
        self.tday = tday
        codes, _ = pd.factorize(tday)
        self.sess = codes.astype(np.int64)
        last = np.zeros(len(bars), bool)
        if len(bars):
            last[:-1] = self.sess[1:] != self.sess[:-1]
            last[-1] = True
        self.sess_last = last
        loc_hour = pd.DatetimeIndex(bars["local"]).hour if "local" in bars else bars.index.hour
        mult = np.ones(len(bars))
        for hr, m in (self.cost.session_spread_mult or {}).items():
            mult[np.asarray(loc_hour) == int(hr)] = m
        self.spread_mult = mult
        # financing: annual rate per bar's trading day
        self.rf = None
        if risk_free is not None and len(risk_free):
            rf = risk_free.reindex(pd.DatetimeIndex(tday).normalize(), method="ffill")
            self.rf = np.nan_to_num(rf.to_numpy(float), nan=0.0)

    # ------------------------------------------------------------------ costs
    def _half_spread(self, i: int, price: float) -> float:
        cs = self.cost
        return 0.5 * (cs.spread_abs + cs.spread_bps * 1e-4 * price) * self.spread_mult[i]

    def _slip(self, price: float) -> float:
        cs = self.cost
        return cs.slippage_abs + cs.slippage_bps * 1e-4 * price

    def _fill(self, i: int, base: float, dq: float, limit: bool = False) -> tuple[float, float]:
        """Return (fill_price, commission) for a signed quantity change dq at base price."""
        adj = self._half_spread(i, base) + (0.0 if limit else self._slip(base))
        px = base + adj if dq > 0 else base - adj
        comm = self.cost.commission_bps * 1e-4 * abs(dq) * px
        return px, comm

    # ------------------------------------------------------------------ run
    def run(self, strategy: Strategy) -> BacktestResult:
        n = len(self.bars)
        strategy.prepare(self.bars)
        dmask = np.asarray(strategy.decision_mask(), bool)
        if dmask.shape[0] != n:
            raise ValueError("decision_mask length mismatch")
        decisions = np.flatnonzero(dmask)
        sess_ends = np.flatnonzero(self.sess_last)
        lat = int(self.cfg.latency_bars)

        cash = float(self.cfg.initial_equity)
        st = PositionState(equity=cash)
        trades: list[dict] = []
        cur_trade: dict | None = None
        change_idx: list[int] = [0]
        change_cash: list[float] = [cash]
        change_qty: list[float] = [0.0]
        financing_total = 0.0
        pending: tuple[int, Action, int] | None = None  # (exec_index, action, decision_index)

        def record_change(i: int):
            if change_idx[-1] == i:
                change_cash[-1] = cash
                change_qty[-1] = st.qty
            else:
                change_idx.append(i)
                change_cash.append(cash)
                change_qty.append(st.qty)

        def close_trade(i: int, px: float, comm: float, reason: str):
            nonlocal cur_trade
            if cur_trade is None:
                return
            q = cur_trade["qty"]
            cur_trade.update(exit_index=i, exit_price=px, exit_reason=reason)
            cur_trade["commission"] += comm
            cur_trade["pnl"] = (q * (px - cur_trade["entry_price"]) + cur_trade["realized"]
                                - cur_trade["commission"] - cur_trade["financing"])
            trades.append(cur_trade)
            cur_trade = None

        def trade_to(i: int, target_qty: float, base_px: float, reason: str, limit: bool = False):
            nonlocal cash, cur_trade
            dq = target_qty - st.qty
            if abs(dq) < 1e-12:
                return
            if self.has_volume and np.isfinite(self.v[i]):
                cap = self.cfg.max_participation * max(self.v[i], 0.0)
                if abs(dq) > cap:
                    dq = np.sign(dq) * cap
                    target_qty = st.qty + dq
                    if abs(dq) < 1e-12:
                        return
            px, comm = self._fill(i, base_px, dq, limit=limit)
            old = st.qty
            # closing / reducing / flipping
            if old != 0 and (np.sign(target_qty) != np.sign(old) or target_qty == 0):
                close_comm = comm * abs(old) / abs(dq)
                cash += old * px  # unwind old quantity at px
                cash -= close_comm
                close_trade(i, px, close_comm, reason)
                st.qty = 0.0
                rem = target_qty
                comm_rem = comm - close_comm
                if rem != 0:
                    cash -= rem * px + comm_rem
                    st.qty = rem
                    cur_trade = dict(entry_index=i, side=int(np.sign(rem)), qty=rem, entry_price=px,
                                     commission=comm_rem, financing=0.0, realized=0.0, tag=reason,
                                     equity_at_entry=cash + rem * px)
                    st.entry_price, st.entry_index = px, i
                    st.high_since_entry, st.low_since_entry = self.h[i], self.l[i]
            elif old == 0:
                cash -= dq * px + comm
                st.qty = dq
                cur_trade = dict(entry_index=i, side=int(np.sign(dq)), qty=dq, entry_price=px,
                                 commission=comm, financing=0.0, realized=0.0, tag=reason,
                                 equity_at_entry=cash + dq * px)
                st.entry_price, st.entry_index = px, i
                st.high_since_entry, st.low_since_entry = self.h[i], self.l[i]
            else:  # same-side resize: average entry price
                cash -= dq * px + comm
                if cur_trade is not None:
                    newq = old + dq
                    if np.sign(dq) == np.sign(old):
                        cur_trade["entry_price"] = (cur_trade["entry_price"] * old + px * dq) / newq
                    else:  # partial reduction: realise P&L on the reduced part
                        cur_trade["realized"] += -dq * (px - cur_trade["entry_price"])
                    cur_trade["qty"] = newq
                    cur_trade["commission"] += comm
                st.qty = old + dq
            if st.qty == 0:
                st.stop = np.nan
                st.take_profit = np.nan
                st.entry_price = np.nan
                st.entry_index = -1
            record_change(i)

        def equity_at_close(i: int) -> float:
            return cash + st.qty * self.c[i]

        # ---- main event loop
        d_ptr = 0
        e_ptr = 0
        cur = int(decisions[0]) if len(decisions) else n
        while cur < n:
            i = cur
            # 1) pending order at open
            if pending is not None and pending[0] == i:
                _, act, di = pending
                pending = None
                if strategy.intraday and self.sess[i] != self.sess[di]:
                    pass  # session changed -> cancel intraday order
                else:
                    if act.target is not None:
                        eq = cash + st.qty * self.c[di]
                        tq = act.target * eq / self.o[i] if act.target != 0 else 0.0
                        trade_to(i, tq, self.o[i], act.tag or "signal")
                    if st.qty != 0:
                        if act.stop is not None:
                            st.stop = act.stop
                        if act.take_profit is not None:
                            st.take_profit = act.take_profit
            # 2) intrabar stop / target
            if st.qty != 0:
                st.high_since_entry = max(st.high_since_entry, self.h[i]) if np.isfinite(st.high_since_entry) else self.h[i]
                st.low_since_entry = min(st.low_since_entry, self.l[i]) if np.isfinite(st.low_since_entry) else self.l[i]
                hit = self._check_exit(i, st)
                if hit is not None:
                    base, reason, is_limit = hit
                    trade_to(i, 0.0, base, reason, limit=is_limit)
            # 3) session end (market on close)
            if self.sess_last[i]:
                if st.qty != 0 and strategy.intraday:
                    trade_to(i, 0.0, self.c[i], "session_close")
                elif st.qty != 0 and self.cfg.financing:
                    nxt = i + 1
                    days = 1 if nxt >= n else max(1, int((self.tday[nxt] - self.tday[i]).days))
                    rate = self.rf[i] if self.rf is not None else 0.0
                    mk = self.cost.financing_markup
                    r = (rate + mk) if st.qty > 0 else max(mk - rate, 0.5 * mk)
                    fin = abs(st.qty) * self.c[i] * r * days / 360.0
                    cash -= fin
                    financing_total += fin
                    if cur_trade is not None:
                        cur_trade["financing"] += fin
                    record_change(i)
            # 4) decision at close
            if dmask[i] or (strategy.every_bar_in_position and st.qty != 0):
                st.equity = equity_at_close(i)
                act = strategy.on_bar(i, st)
                if act is not None:
                    if act.target is None:
                        # stop/target updates act from the next bar
                        if st.qty != 0:
                            if act.stop is not None:
                                st.stop = act.stop
                            if act.take_profit is not None:
                                st.take_profit = act.take_profit
                        elif pending is not None:
                            if act.stop is not None:
                                pending[1].stop = act.stop
                            if act.take_profit is not None:
                                pending[1].take_profit = act.take_profit
                    else:
                        ex = i + 1 + lat
                        if ex < n:
                            pending = (ex, act, i)
            # ---- next event
            while d_ptr < len(decisions) and decisions[d_ptr] <= i:
                d_ptr += 1
            while e_ptr < len(sess_ends) and sess_ends[e_ptr] <= i:
                e_ptr += 1
            nxt_candidates = []
            if d_ptr < len(decisions):
                nxt_candidates.append(int(decisions[d_ptr]))
            if pending is not None:
                nxt_candidates.append(pending[0])
            if st.qty != 0:
                if strategy.every_bar_in_position:
                    nxt_candidates.append(i + 1)
                if e_ptr < len(sess_ends):
                    nxt_candidates.append(int(sess_ends[e_ptr]))
            nxt = min(nxt_candidates) if nxt_candidates else n
            if st.qty != 0 and nxt > i + 1:
                hit_i = self._scan_exit(i + 1, min(nxt, n), st)
                if hit_i is not None:
                    # keep path extremes up to the hit bar
                    nxt = hit_i
                # update extremes for the skipped bars (used by trailing logic)
                end = nxt if nxt <= n else n
                if end > i + 1:
                    st.high_since_entry = max(st.high_since_entry, float(np.max(self.h[i + 1:end])))
                    st.low_since_entry = min(st.low_since_entry, float(np.min(self.l[i + 1:end])))
            cur = nxt

        if cur_trade is not None:  # close open position at last price (mark)
            trade_to(n - 1, 0.0, self.c[n - 1], "end_of_data")

        return self._assemble(strategy, trades, change_idx, change_cash, change_qty, financing_total)

    # ------------------------------------------------------------------ exits
    def _check_exit(self, i: int, st: PositionState):
        s, tp = st.stop, st.take_profit
        if st.qty > 0:
            if np.isfinite(s) and self.l[i] <= s:
                return (min(s, self.o[i]) if self.o[i] < s else s), "stop", False
            if np.isfinite(tp) and self.h[i] >= tp:
                return (max(tp, self.o[i]) if self.o[i] > tp else tp), "target", True
        elif st.qty < 0:
            if np.isfinite(s) and self.h[i] >= s:
                return (max(s, self.o[i]) if self.o[i] > s else s), "stop", False
            if np.isfinite(tp) and self.l[i] <= tp:
                return (min(tp, self.o[i]) if self.o[i] < tp else tp), "target", True
        return None

    def _scan_exit(self, a: int, b: int, st: PositionState) -> int | None:
        """First bar in [a, b) where stop or target is touched (vectorised)."""
        if a >= b:
            return None
        s, tp = st.stop, st.take_profit
        hit = np.zeros(b - a, bool)
        if st.qty > 0:
            if np.isfinite(s):
                hit |= self.l[a:b] <= s
            if np.isfinite(tp):
                hit |= self.h[a:b] >= tp
        else:
            if np.isfinite(s):
                hit |= self.h[a:b] >= s
            if np.isfinite(tp):
                hit |= self.l[a:b] <= tp
        if hit.any():
            return a + int(np.argmax(hit))
        return None

    # ------------------------------------------------------------------ results
    def _assemble(self, strategy, trades, change_idx, change_cash, change_qty, financing_total) -> BacktestResult:
        n = len(self.bars)
        idx = np.asarray(change_idx)
        cash_arr = np.asarray(change_cash)
        qty_arr = np.asarray(change_qty)
        pos = np.searchsorted(idx, np.arange(n), side="right") - 1
        cash_b = cash_arr[pos]
        qty_b = qty_arr[pos]
        equity = cash_b + qty_b * self.c
        eq = pd.Series(equity, index=self.bars.index, name="equity")
        exposure = np.abs(qty_b * self.c) / np.where(equity > 0, equity, np.nan)
        # daily aggregation at session ends
        ends = self.sess_last
        dts = self.tday[ends]
        deq = pd.Series(equity[ends], index=dts)
        dexp = pd.Series(pd.Series(exposure).groupby(self.sess).mean().to_numpy(), index=dts)
        ret = deq.pct_change()
        ret.iloc[0] = deq.iloc[0] / self.cfg.initial_equity - 1.0
        daily = pd.DataFrame({"equity": deq, "ret": ret, "exposure": dexp})
        # trades frame
        tdf = pd.DataFrame(trades)
        if len(tdf):
            ts = self.bars.index
            tdf["entry_time"] = ts[tdf["entry_index"].to_numpy()]
            tdf["exit_time"] = ts[tdf["exit_index"].to_numpy()]
            tdf["bars_held"] = tdf["exit_index"] - tdf["entry_index"] + 1
            notional = (tdf["qty"].abs() * tdf["entry_price"])
            tdf["ret_notional"] = tdf["pnl"] / notional  # unlevered net return per trade
            tdf["ret_equity"] = tdf["pnl"] / tdf["equity_at_entry"]
            gross = tdf["qty"] * (tdf["exit_price"] - tdf["entry_price"])
            tdf["gross_pnl_after_spread"] = gross
            mfe, mae = [], []
            for a, b, sd, ep in zip(tdf["entry_index"], tdf["exit_index"], tdf["side"], tdf["entry_price"]):
                hh = self.h[a:b + 1].max()
                ll = self.l[a:b + 1].min()
                if sd > 0:
                    mfe.append(hh / ep - 1)
                    mae.append(ll / ep - 1)
                else:
                    mfe.append(1 - ll / ep)
                    mae.append(1 - hh / ep)
            tdf["mfe"] = mfe
            tdf["mae"] = mae
            tdf["tday"] = self.tday[tdf["entry_index"].to_numpy()]
        meta = {"financing_total": financing_total, "has_volume": bool(self.has_volume),
                "cost_spec": self.cost.__dict__.copy()}
        return BacktestResult(trades=tdf, daily=daily, equity_bar=eq, config=self.cfg,
                              strategy=strategy.describe(), instrument=self.inst.symbol,
                              n_bars=n, meta=meta)
