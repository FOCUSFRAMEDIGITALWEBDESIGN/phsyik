"""Instrument registry: data source, trading sessions and default cost model.

Cost assumptions are *models*, not observed historical quotes (the free
1-minute sources used here carry no bid/ask). They are deliberately set at
realistic-to-conservative levels for an active trader and are stress-tested
at 2x / 3x in every strategy evaluation. See docs/COST_MODEL.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass(frozen=True)
class CostSpec:
    """Per-side transaction cost model.

    A fill price is moved against the trader by
        half_spread + slippage
    where half_spread = 0.5 * (spread_abs + spread_bps * 1e-4 * price)
          slippage    = slippage_abs + slippage_bps * 1e-4 * price
    Commission is charged on notional: commission_bps * 1e-4 * |qty * price|.
    Financing (annualised, ACT/360) is charged on notional of positions held
    across a session boundary: benchmark_rate + markup for longs,
    markup - benchmark_rate (floored at markup*0.5) for shorts in CFD/FX style.
    """

    spread_abs: float = 0.0
    spread_bps: float = 0.0
    slippage_abs: float = 0.0
    slippage_bps: float = 0.0
    commission_bps: float = 0.0
    financing_markup: float = 0.025  # 2.5 % p.a. broker markup
    session_spread_mult: dict = field(default_factory=dict)  # local-hour -> multiplier

    def scaled(self, factor: float) -> "CostSpec":
        return CostSpec(
            spread_abs=self.spread_abs * factor,
            spread_bps=self.spread_bps * factor,
            slippage_abs=self.slippage_abs * factor,
            slippage_bps=self.slippage_bps * factor,
            commission_bps=self.commission_bps * factor,
            financing_markup=self.financing_markup * factor,
            session_spread_mult=dict(self.session_spread_mult),
        )

    def with_extra_slippage(self, extra_bps: float) -> "CostSpec":
        d = asdict(self)
        d["slippage_bps"] = self.slippage_bps + extra_bps
        return CostSpec(**d)


@dataclass(frozen=True)
class Instrument:
    symbol: str
    name: str
    asset_class: str  # index | fx | metal | crypto
    source: str  # e.g. "histdata:spxusd"
    session_tz: str  # timezone used for sessions / trading days
    rth: tuple[str, str] | None  # regular trading hours (local), None = 24h
    day_roll: str  # local time at which a new trading day starts
    cost: CostSpec
    yahoo_daily: str | None = None  # Yahoo ticker used for long daily history
    periods_per_year: int = 252
    has_volume: bool = False
    notes: str = ""


# FX / metals: wider spreads around the 17:00 NY rollover (low liquidity)
_FX_SESSION_MULT = {16: 1.5, 17: 3.0, 18: 2.0, 19: 1.5}

INSTRUMENTS: dict[str, Instrument] = {
    "SPX500": Instrument(
        symbol="SPX500", name="S&P 500 (index CFD, HistData SPXUSD)", asset_class="index",
        source="histdata:spxusd", session_tz="America/New_York", rth=("09:30", "16:00"),
        day_roll="18:00",
        # ~SPY-equivalent: 1.3 bp per side (commission 0.9bp + slippage 0.25bp + half-spread 0.15bp)
        cost=CostSpec(spread_bps=0.3, slippage_bps=0.25, commission_bps=0.9),
        yahoo_daily="SPY",
        notes="CFD quote stream (bid); RTH subset used as SPY proxy. No volume.",
    ),
    "NDX100": Instrument(
        symbol="NDX100", name="NASDAQ 100 (index CFD, HistData NSXUSD)", asset_class="index",
        source="histdata:nsxusd", session_tz="America/New_York", rth=("09:30", "16:00"),
        day_roll="18:00",
        cost=CostSpec(spread_bps=0.4, slippage_bps=0.3, commission_bps=0.9),
        yahoo_daily="QQQ",
        notes="CFD quote stream (bid). No volume.",
    ),
    "DAX40": Instrument(
        symbol="DAX40", name="DAX (index CFD, HistData GRXEUR)", asset_class="index",
        source="histdata:grxeur", session_tz="Europe/Berlin", rth=("09:00", "17:30"),
        day_roll="00:00",
        cost=CostSpec(spread_bps=0.8, slippage_bps=0.3, commission_bps=0.3),
        yahoo_daily="^GDAXI",
        notes="CFD quote stream (bid). No volume.",
    ),
    "XAUUSD": Instrument(
        symbol="XAUUSD", name="Gold spot (HistData XAUUSD)", asset_class="metal",
        source="histdata:xauusd", session_tz="America/New_York", rth=None, day_roll="17:00",
        # ECN-style: 0.30 USD raw spread, 0.25 bp commission per side, 0.05 USD slippage
        cost=CostSpec(spread_abs=0.30, slippage_abs=0.05, commission_bps=0.25,
                      session_spread_mult=_FX_SESSION_MULT),
        yahoo_daily="GC=F",
        notes="Spot quote stream. No volume.",
    ),
    "EURUSD": Instrument(
        symbol="EURUSD", name="EUR/USD (HistData)", asset_class="fx",
        source="histdata:eurusd", session_tz="America/New_York", rth=None, day_roll="17:00",
        cost=CostSpec(spread_abs=0.00005, slippage_abs=0.00001, commission_bps=0.3,
                      session_spread_mult=_FX_SESSION_MULT),
        yahoo_daily="EURUSD=X",
        notes="Spot quote stream. No volume.",
    ),
    "GBPUSD": Instrument(
        symbol="GBPUSD", name="GBP/USD (HistData)", asset_class="fx",
        source="histdata:gbpusd", session_tz="America/New_York", rth=None, day_roll="17:00",
        cost=CostSpec(spread_abs=0.00008, slippage_abs=0.00002, commission_bps=0.3,
                      session_spread_mult=_FX_SESSION_MULT),
        yahoo_daily="GBPUSD=X",
        notes="Spot quote stream. No volume.",
    ),
    "BTCUSD": Instrument(
        symbol="BTCUSD", name="Bitcoin (Binance BTC/USDT spot klines)", asset_class="crypto",
        source="hf:humblefool06/btc-usdt-1m-candles", session_tz="UTC", rth=None,
        day_roll="00:00",
        # taker fee 5 bp (perp VIP0 level) + 0.5 bp half-spread + 1 bp slippage
        cost=CostSpec(spread_bps=1.0, slippage_bps=1.0, commission_bps=5.0, financing_markup=0.05),
        yahoo_daily="BTC-USD", periods_per_year=365, has_volume=True,
        notes="Exchange trades with base-asset volume.",
    ),
    "ETHUSD": Instrument(
        symbol="ETHUSD", name="Ethereum (Binance ETH/USDT spot klines)", asset_class="crypto",
        source="hf:humblefool06/eth-usdt-1m-candles", session_tz="UTC", rth=None,
        day_roll="00:00",
        cost=CostSpec(spread_bps=1.5, slippage_bps=1.5, commission_bps=5.0, financing_markup=0.05),
        yahoo_daily="ETH-USD", periods_per_year=365, has_volume=True,
        notes="Exchange trades with base-asset volume.",
    ),
}


def get_instrument(symbol: str) -> Instrument:
    try:
        return INSTRUMENTS[symbol.upper()]
    except KeyError as exc:  # pragma: no cover - defensive
        raise KeyError(f"Unknown instrument {symbol!r}; known: {sorted(INSTRUMENTS)}") from exc
