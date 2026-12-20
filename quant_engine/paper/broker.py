"""Paper brokers.

* ``LocalPaperBroker`` - in-process simulator using the same cost model as the
  backtester (spread, slippage, commission). Fills market orders at the next
  available price plus costs.
* ``AlpacaPaperBroker`` - adapter for Alpaca's *paper* API only. The base URL is
  hard-wired to the paper endpoint and any attempt to point it at the live
  endpoint raises. Credentials come from environment variables
  ``APCA_API_KEY_ID`` / ``APCA_API_SECRET_KEY``; without them the adapter is
  unavailable (and the system uses the local simulator).

NO REAL-MONEY ORDERS: there is no code path in this package that targets a
live trading endpoint.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..data.instruments import CostSpec, get_instrument

PAPER_URL = "https://paper-api.alpaca.markets"
LIVE_MARKERS = ("api.alpaca.markets",)


@dataclass
class Fill:
    ts: str
    symbol: str
    qty: float
    price: float
    commission: float
    reason: str = ""


@dataclass
class Account:
    cash: float
    positions: dict = field(default_factory=dict)  # symbol -> qty
    avg_price: dict = field(default_factory=dict)
    realized: float = 0.0
    fills: list = field(default_factory=list)


class LocalPaperBroker:
    name = "local"

    def __init__(self, initial_cash: float = 10_000.0, currency: str = "EUR"):
        self.acct = Account(cash=initial_cash)
        self.currency = currency
        self.last: dict[str, float] = {}

    def mark(self, symbol: str, price: float):
        self.last[symbol] = price

    def equity(self) -> float:
        return self.acct.cash + sum(q * self.last.get(s, self.acct.avg_price.get(s, 0)) for s, q in self.acct.positions.items())

    def gross_exposure(self, exclude: str | None = None) -> float:
        return sum(abs(q * self.last.get(s, 0)) for s, q in self.acct.positions.items() if s != exclude)

    def position(self, symbol: str) -> float:
        return self.acct.positions.get(symbol, 0.0)

    def submit(self, symbol: str, qty: float, price: float, ts=None, reason: str = "") -> Fill | None:
        if abs(qty) < 1e-12:
            return None
        # positions may be keyed "strategy|INSTRUMENT" (one book per strategy); costs follow the instrument
        cs: CostSpec = get_instrument(symbol.split("|")[-1]).cost
        adj = 0.5 * (cs.spread_abs + cs.spread_bps * 1e-4 * price) + cs.slippage_abs + cs.slippage_bps * 1e-4 * price
        px = price + adj if qty > 0 else price - adj
        comm = cs.commission_bps * 1e-4 * abs(qty) * px
        old = self.acct.positions.get(symbol, 0.0)
        new = old + qty
        # realised P&L on the reduced part
        if old != 0 and (new == 0 or (old > 0) != (new > 0) or abs(new) < abs(old)):
            closed = old if (new == 0 or (old > 0) != (new > 0)) else -qty
            self.acct.realized += closed * (px - self.acct.avg_price.get(symbol, px))
        if new == 0:
            self.acct.positions.pop(symbol, None)
            self.acct.avg_price.pop(symbol, None)
        else:
            if old == 0 or (old > 0) != (new > 0):
                self.acct.avg_price[symbol] = px
            elif abs(new) > abs(old):
                self.acct.avg_price[symbol] = (self.acct.avg_price[symbol] * old + px * qty) / new
            self.acct.positions[symbol] = new
        self.acct.cash -= qty * px + comm
        f = Fill(ts=str(ts or datetime.now(timezone.utc)), symbol=symbol, qty=qty, price=px, commission=comm, reason=reason)
        self.acct.fills.append(f)
        self.last[symbol] = price
        return f


class AlpacaPaperBroker:  # pragma: no cover - requires network + credentials
    """Minimal REST adapter for Alpaca *paper* trading (US equities/ETFs, crypto)."""
    name = "alpaca_paper"
    SYMBOL_MAP = {"SPX500": "SPY", "NDX100": "QQQ", "XAUUSD": "GLD", "BTCUSD": "BTC/USD", "ETHUSD": "ETH/USD"}

    def __init__(self, base_url: str = PAPER_URL):
        if any(m in base_url and "paper" not in base_url for m in LIVE_MARKERS):
            raise PermissionError("Live trading endpoints are not allowed. Paper trading only.")
        if base_url.rstrip("/") != PAPER_URL:
            raise PermissionError(f"Only {PAPER_URL} is permitted")
        self.base = PAPER_URL
        self.key = os.environ.get("APCA_API_KEY_ID")
        self.secret = os.environ.get("APCA_API_SECRET_KEY")
        if not (self.key and self.secret):
            raise RuntimeError("Alpaca paper credentials not configured (APCA_API_KEY_ID / APCA_API_SECRET_KEY)")
        import requests

        self.s = requests.Session()
        self.s.headers.update({"APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret})

    def account(self) -> dict:
        return self.s.get(f"{self.base}/v2/account", timeout=15).json()

    def positions(self) -> list:
        return self.s.get(f"{self.base}/v2/positions", timeout=15).json()

    def submit(self, symbol: str, qty: float, side: str, client_id: str | None = None) -> dict:
        sym = self.SYMBOL_MAP.get(symbol, symbol)
        body = {"symbol": sym, "qty": str(abs(qty)), "side": side, "type": "market",
                "time_in_force": "gtc" if "/" in sym else "day"}
        if client_id:
            body["client_order_id"] = client_id
        return self.s.post(f"{self.base}/v2/orders", json=body, timeout=15).json()

    def close_all(self) -> dict:
        return self.s.delete(f"{self.base}/v2/positions", timeout=15).json()


def available_brokers() -> dict:
    ok = bool(os.environ.get("APCA_API_KEY_ID") and os.environ.get("APCA_API_SECRET_KEY"))
    return {"local": True, "alpaca_paper": ok, "alpaca_note": None if ok else
            "Set APCA_API_KEY_ID/APCA_API_SECRET_KEY for Alpaca paper; the network policy must allow paper-api.alpaca.markets."}
