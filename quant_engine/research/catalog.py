"""Catalogue of pre-registered strategy studies (grids are fixed *before* running).

Reference values ("Quant Moeller") are unverified comparison data from the task
brief. They are displayed next to our results but never used for selection.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..strategies.daily import overnight_drift, pairs_trading, tsmom
from ..strategies.library import (ATRCandleBreakout, FixReversal, IntradayMeanReversion, MultiSpeedMomentum,
                                  OpeningRangeBreakout, PostNewsMomentum, VolatilityCompression)
from ..strategies.noise_band import NoiseBand

REF = {
    "noise_band": {"source": "Quant Moeller (unverified)", "win_rate": 0.48, "profit_factor": 1.35, "n_trades": 4933},
    "xau_3x_speed": {"source": "Quant Moeller (unverified)", "win_rate": 0.45, "profit_factor": 1.24, "n_trades": 1634},
    "mic_e2": {"source": "Quant Moeller (unverified; algorithm unknown, mapped to vol-compression/momentum ignition)",
               "win_rate": 0.44, "profit_factor": 1.47},
    "atr_candle": {"source": "Quant Moeller (unverified)", "win_rate": 0.19, "profit_factor": 1.52, "n_trades": 700},
    "noise_band_paper": {"source": "Zarattini, Aziz & Barbon (2024), SFI RP 24-97 (SPY 2007-2024, via summaries)",
                         "ann_return": 0.196, "sharpe": 1.33, "max_dd": -0.25},
}


@dataclass
class StudySpec:
    study: str
    cls: object
    instrument: str
    tf: str = "1m"
    rth_only: bool = False
    grid: dict = field(default_factory=dict)
    base_params: dict = field(default_factory=dict)
    description: str = ""
    reference: dict = field(default_factory=dict)
    start: str | None = None


NB_GRID = {"k": [0.75, 1.0, 1.25, 1.5], "lookback_days": [10, 14, 20], "stop_mode": ["band", "vwap"], "grid_min": [30, 60]}

EVENT_STUDIES: list[StudySpec] = [
    # ---- Noise band family
    StudySpec("noise_band", NoiseBand, "SPX500", "1m", True, NB_GRID,
              description="Dynamic noise band intraday momentum, vol-targeted 2%/day, max 4x (S&P 500 RTH).",
              reference={"quant_moeller": REF["noise_band"], "paper": REF["noise_band_paper"]}),
    StudySpec("noise_band", NoiseBand, "NDX100", "1m", True, NB_GRID,
              description="Noise band on NASDAQ 100 RTH.", reference={"quant_moeller": REF["noise_band"]}),
    StudySpec("noise_band", NoiseBand, "DAX40", "1m", True, NB_GRID,
              base_params={"session_open": "09:00", "first_check": "09:30", "last_entry": "17:00"},
              description="Noise band on DAX Xetra session.", reference={"quant_moeller": REF["noise_band"]}),
    StudySpec("noise_band", NoiseBand, "BTCUSD", "1m", False,
              {"k": [1.0, 1.5, 2.0], "lookback_days": [14, 28], "stop_mode": ["band", "vwap"], "grid_min": [60]},
              base_params={"session_open": "00:00", "first_check": "01:00", "last_entry": "23:00",
                           "max_leverage": 2.0, "target_vol": 0.03},
              description="Noise band transferred to Bitcoin (UTC day, real VWAP from volume).",
              reference={"quant_moeller": REF["noise_band"]}),
    # ---- Gold multi-speed momentum
    StudySpec("multi_speed_momentum", MultiSpeedMomentum, "XAUUSD", "15m", False,
              {"speed": [1.0, 2.0, 3.0], "entry_z": [0.5, 1.0, 1.5], "trail_atr": [2.0, 3.0, 4.0]},
              description="Gold multi-speed ATR-normalised momentum with vol-expansion and HTF confirmation.",
              reference={"quant_moeller": REF["xau_3x_speed"]}),
    # ---- Gold volatility compression
    StudySpec("volatility_compression", VolatilityCompression, "XAUUSD", "15m", False,
              {"bbw_pct": [0.1, 0.2], "range_n": [12, 24], "rr": [1.5, 2.0, 3.0], "use_squeeze": [False, True]},
              description="Gold breakout after volatility contraction (BB width / ATR compression / squeeze).",
              reference={"quant_moeller": REF["mic_e2"]}),
    # ---- ATR candle breakout
    *[StudySpec("atr_candle_breakout", ATRCandleBreakout, sym, "1h", False,
                {"impulse": [1.5, 2.0, 2.5], "body": [0.6, 0.75], "chandelier": [2.0, 3.0, 4.0]},
                description=f"ATR impulse-candle continuation with chandelier exit ({sym}, 1h).",
                reference={"quant_moeller": REF["atr_candle"]})
      for sym in ["XAUUSD", "SPX500", "NDX100", "DAX40", "EURUSD", "GBPUSD", "BTCUSD", "ETHUSD"]],
    # ---- Opening range breakout
    *[StudySpec("opening_range_breakout", OpeningRangeBreakout, sym, "1m", True,
                {"or_minutes": [5, 15, 30], "mode": ["breakout", "first_candle"], "stop_atr_frac": [0.05, 0.1, 0.25]},
                base_params=bp, description=f"Opening range breakout ({sym} cash session).")
      for sym, bp in [("SPX500", {}), ("NDX100", {}),
                      ("DAX40", {"session_open": "09:00", "last_entry": "12:00"})]],
    # ---- Intraday mean reversion / VWAP reversion
    *[StudySpec("intraday_mean_reversion", IntradayMeanReversion, sym, "5m", sym in ("SPX500",),
                {"entry_z": [2.0, 2.5, 3.0], "z_window": [12, 24], "max_hold": [6, 12]},
                description=f"Fade deviations from session VWAP ({sym}, 5m; TWAP proxy without volume).")
      for sym in ["SPX500", "EURUSD", "XAUUSD", "BTCUSD"]],
    # ---- London fix reversal
    StudySpec("fix_reversal", FixReversal, "XAUUSD", "1m", False,
              {"anchor": ["gold_am_fix", "gold_pm_fix"], "pre": [15, 30, 60], "hold": [30, 60],
               "min_move_sd": [0.5, 1.0, 1.5]},
              description="Fade the pre-fix move after the LBMA gold auction."),
    *[StudySpec("fix_reversal", FixReversal, sym, "1m", False,
                {"anchor": ["wmr_fx_fix"], "pre": [15, 30, 60], "hold": [15, 30, 60], "min_move_sd": [0.5, 1.0, 1.5]},
                description=f"Fade the pre-fix move after the WM/R 4pm London fix ({sym}).")
      for sym in ["EURUSD", "GBPUSD"]],
    # ---- Post-news momentum
    *[StudySpec("post_news_momentum", PostNewsMomentum, sym, "1m", False,
                {"z": [5.0, 7.0], "delay": [1, 5], "hold": [15, 30, 60], "direction": ["follow", "fade"]},
                description=f"Trade after causally detected news-like shocks ({sym}).")
      for sym in ["EURUSD", "XAUUSD", "SPX500"]],
]

DAILY_STUDIES = [
    ("tsmom", tsmom, "MULTI_ASSET", {"lookback": [63, 126, 252], "rebalance": [5, 21], "target_vol": [0.10]},
     "Time-series momentum across 8 markets (Moskowitz, Ooi & Pedersen 2012), vol-targeted."),
    ("overnight_drift", overnight_drift, "SPY", {"ticker": ["SPY"], "side": ["overnight"], "filter": [None, "after_down_day"]},
     "Hold SPY overnight only (close->open), dividend-adjusted, 2 trades/day."),
    ("overnight_drift", overnight_drift, "QQQ", {"ticker": ["QQQ"], "side": ["overnight"], "filter": [None, "after_down_day"]},
     "Hold QQQ overnight only."),
    *[("pairs_trading", pairs_trading, pair, {"pair": [pair], "entry_z": [1.5, 2.0, 2.5], "formation": [126, 252],
                                              "hedge": ["ols", "kalman"]},
       f"Cointegration pairs trading {pair} with OLS or Kalman hedge ratio.")
      for pair in ["SPY_QQQ", "EUR_GBP", "BTC_ETH", "GLD_SPY"]],
]
