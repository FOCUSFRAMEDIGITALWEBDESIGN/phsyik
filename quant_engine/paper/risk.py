"""Risk management for paper trading: position limits, loss limits, kill switch."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


@dataclass
class RiskLimits:
    max_gross_leverage: float = 2.0  # sum |notional| / equity
    max_position_leverage: float = 1.0  # per instrument
    daily_loss_limit: float = 0.02  # stop trading for the day after -2 %
    max_drawdown_kill: float = 0.10  # kill switch: flatten & halt after -10 % from peak
    max_orders_per_day: int = 200
    max_order_notional: float = 25_000.0


@dataclass
class RiskState:
    peak_equity: float
    day_start_equity: float
    day: str = ""
    orders_today: int = 0
    killed: bool = False
    kill_reason: str = ""
    halted_today: bool = False
    events: list = field(default_factory=list)


class RiskManager:
    def __init__(self, limits: RiskLimits, equity: float):
        self.limits = limits
        self.state = RiskState(peak_equity=equity, day_start_equity=equity)

    def _log(self, kind: str, msg: str, ts=None):
        self.state.events.append({"ts": str(ts or datetime.now(timezone.utc)), "kind": kind, "msg": msg})

    def on_new_day(self, day: str, equity: float):
        if day != self.state.day:
            self.state.day = day
            self.state.day_start_equity = equity
            self.state.orders_today = 0
            self.state.halted_today = False

    def update_equity(self, equity: float, ts=None) -> list[str]:
        """Returns a list of actions required ('flatten', 'halt_day', 'kill')."""
        acts = []
        s, L = self.state, self.limits
        s.peak_equity = max(s.peak_equity, equity)
        dd = equity / s.peak_equity - 1
        if not s.killed and dd <= -L.max_drawdown_kill:
            s.killed = True
            s.kill_reason = f"drawdown {dd:.2%} breached {-L.max_drawdown_kill:.0%}"
            self._log("KILL_SWITCH", s.kill_reason, ts)
            acts += ["flatten", "kill"]
        day_ret = equity / s.day_start_equity - 1
        if not s.halted_today and day_ret <= -L.daily_loss_limit:
            s.halted_today = True
            self._log("DAILY_LOSS_LIMIT", f"day return {day_ret:.2%}", ts)
            acts += ["flatten", "halt_day"]
        return acts

    def check_order(self, symbol: str, target_notional: float, equity: float, gross_other: float) -> tuple[bool, float, str]:
        """Clip / reject an order according to limits. Returns (allowed, notional, reason)."""
        s, L = self.state, self.limits
        if s.killed:
            return False, 0.0, "kill switch active"
        if s.halted_today and target_notional != 0:
            return False, 0.0, "daily loss limit reached"
        if s.orders_today >= L.max_orders_per_day:
            return False, 0.0, "max orders per day"
        cap = min(L.max_position_leverage * equity, L.max_order_notional,
                  max(0.0, L.max_gross_leverage * equity - gross_other))
        n = max(-cap, min(cap, target_notional))
        reason = "ok" if n == target_notional else "clipped by risk limits"
        return True, n, reason

    def manual_kill(self, reason: str = "manual"):
        self.state.killed = True
        self.state.kill_reason = reason
        self._log("KILL_SWITCH", reason)

    def reset_kill(self):
        self.state.killed = False
        self.state.kill_reason = ""
        self._log("RESET", "kill switch reset")

    def snapshot(self) -> dict:
        return {"limits": asdict(self.limits), "state": asdict(self.state)}
