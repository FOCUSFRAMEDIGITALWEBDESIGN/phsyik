# Studienergebnisse (automatisch erzeugt)

Erzeugt von `scripts/summarize_studies.py` aus `results/studies/*.json`. Alle Kennzahlen sind nach Kosten (Spread, Slippage, Kommission, Finanzierung). Sharpe annualisiert. *Dev* = Entwicklungsdaten (erste 80 %), *WF* = Walk-Forward-OOS innerhalb Dev, *Holdout* = letzte 20 %, genau einmal ausgewertet.

Anzahl Studien: **25** — ACCEPT: 0, CANDIDATE: 1, REJECT: 24

## Übersicht

| Studie | Markt | TF | Dev Sharpe | WF Sharpe | WF PSR | DSR | PBO | Kosten×2 Sharpe | Holdout Sharpe | Holdout PSR | Holdout Rendite | Urteil |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tsmom | MULTI_ASSET | 1d | 0.74 | 0.69 | 1.00 | 1.00 | 0.36 | 0.73 | 0.36 | 0.82 | 9.2% | **CANDIDATE (development evidence only; holdout not confirming)** |
| atr_candle_breakout | ETHUSD | 1h | 0.66 | 0.70 | 0.95 | 0.11 | 0.13 | 0.40 | 0.88 | 0.89 | 57.6% | **REJECT** |
| noise_band | NDX100 | 1m | 0.55 | 0.60 | 0.97 | 0.65 | 0.05 | -0.14 | 0.58 | 0.84 | 15.9% | **REJECT** |
| overnight_drift | QQQ | 1d | 0.32 | 0.59 | 0.99 | 0.87 | – | -0.20 | 0.18 | 0.66 | 8.4% | **REJECT** |
| noise_band | BTCUSD | 1m | 0.34 | 0.55 | 0.91 | 0.06 | 0.00 | -0.72 | -1.72 | 0.02 | -66.3% | **REJECT** |
| overnight_drift | SPY | 1d | 0.19 | 0.29 | 0.89 | 0.76 | – | -0.19 | 0.37 | 0.80 | 14.3% | **REJECT** |
| atr_candle_breakout | BTCUSD | 1h | 0.54 | 0.21 | 0.68 | 0.03 | 0.21 | 0.22 | -1.93 | 0.01 | -51.3% | **REJECT** |
| atr_candle_breakout | EURUSD | 1h | 0.38 | 0.14 | 0.72 | 0.40 | 0.24 | 0.07 | 0.09 | 0.58 | 1.2% | **REJECT** |
| noise_band | SPX500 | 1m | 0.39 | 0.05 | 0.56 | 0.33 | 0.17 | -0.24 | 0.24 | 0.66 | 5.8% | **REJECT** |
| pairs_trading | EUR_GBP | 1d | 0.52 | 0.03 | 0.54 | 0.47 | 0.37 | 0.51 | 0.25 | 0.73 | 0.1% | **REJECT** |
| opening_range_breakout | NDX100 | 1m | 0.17 | 0.01 | 0.51 | 0.03 | 0.23 | -0.53 | 0.53 | 0.82 | 16.5% | **REJECT** |
| atr_candle_breakout | DAX40 | 1h | 0.43 | -0.01 | 0.49 | 0.63 | 0.28 | 0.21 | -0.21 | 0.36 | -3.8% | **REJECT** |
| pairs_trading | GLD_SPY | 1d | 0.28 | -0.04 | 0.45 | 0.68 | 0.55 | 0.25 | 0.00 | 0.50 | 0.0% | **REJECT** |
| noise_band | DAX40 | 1m | 0.16 | -0.07 | 0.42 | 0.14 | 0.21 | -0.43 | 0.27 | 0.68 | 7.6% | **REJECT** |
| atr_candle_breakout | GBPUSD | 1h | 0.22 | -0.14 | 0.29 | 0.16 | 0.15 | -0.21 | -0.61 | 0.09 | -15.5% | **REJECT** |
| atr_candle_breakout | NDX100 | 1h | -0.00 | -0.17 | 0.31 | 0.19 | 0.44 | -0.47 | -0.25 | 0.34 | -12.5% | **REJECT** |
| pairs_trading | SPY_QQQ | 1d | 0.60 | -0.24 | 0.14 | 0.55 | 0.08 | 0.57 | 0.05 | 0.55 | 0.1% | **REJECT** |
| opening_range_breakout | SPX500 | 1m | -0.24 | -0.24 | 0.24 | 0.00 | 0.11 | -0.99 | -0.02 | 0.49 | -1.7% | **REJECT** |
| opening_range_breakout | DAX40 | 1m | 0.17 | -0.37 | 0.15 | 0.20 | 0.36 | -0.60 | -0.78 | 0.12 | -10.2% | **REJECT** |
| atr_candle_breakout | XAUUSD | 1h | 0.08 | -0.41 | 0.10 | 0.05 | 0.24 | -0.24 | -0.00 | 0.50 | -0.9% | **REJECT** |
| pairs_trading | BTC_ETH | 1d | 0.34 | -0.85 | 0.01 | 0.41 | 0.55 | 0.30 | 0.00 | 0.50 | 0.0% | **REJECT** |
| atr_candle_breakout | SPX500 | 1h | -0.18 | -0.92 | 0.00 | 0.06 | 0.57 | -0.59 | -0.30 | 0.30 | -5.6% | **REJECT** |
| multi_speed_momentum | XAUUSD | 15m | -1.26 | -1.04 | 0.00 | 0.00 | 0.00 | -2.63 | -1.40 | 0.01 | -37.1% | **REJECT** |
| volatility_compression | XAUUSD | 15m | -0.71 | -1.08 | 0.00 | 0.00 | 0.06 | -1.76 | -0.89 | 0.06 | -26.9% | **REJECT** |
| intraday_mean_reversion | SPX500 | 5m | -8.21 | -8.48 | 0.00 | 0.00 | 0.00 | -10.92 | -7.51 | 0.00 | -76.0% | **REJECT** |

## Trade-Statistik (ereignisbasierte Studien)

| Studie | Markt | Parameter | Trials | Dev Trades | Dev Trefferquote | Dev PF | PF ohne Top-5 % | Holdout Trades | Holdout Trefferquote | Holdout PF | Holdout MDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| atr_candle_breakout | ETHUSD | `impulse=2.5,body=0.75,chandelier=4.0` | 18 | 516 | 39.7% | 1.16 | 0.59 | 146 | 37.0% | 1.20 | -22.0% |
| noise_band | NDX100 | `k=1.5,lookback_days=20,stop_mode=band,grid_min=30` | 48 | 1507 | 38.0% | 1.14 | 0.65 | 355 | 43.4% | 1.15 | -12.1% |
| noise_band | BTCUSD | `k=2.0,lookback_days=14,stop_mode=band` | 12 | 2002 | 28.6% | 1.04 | 0.37 | 558 | 27.1% | 0.69 | -70.1% |
| atr_candle_breakout | BTCUSD | `impulse=2.5,body=0.75,chandelier=4.0` | 18 | 566 | 35.7% | 1.13 | 0.65 | 175 | 31.4% | 0.58 | -55.3% |
| atr_candle_breakout | EURUSD | `impulse=2.5,body=0.75,chandelier=3.0` | 18 | 1339 | 38.5% | 1.14 | 0.68 | 310 | 36.1% | 1.02 | -9.2% |
| noise_band | SPX500 | `k=1.5,lookback_days=20,stop_mode=vwap,grid_min=60` | 48 | 1111 | 39.7% | 1.10 | 0.65 | 279 | 44.8% | 1.06 | -17.1% |
| opening_range_breakout | NDX100 | `or_minutes=30,mode=first_candle,stop_atr_frac=0.25` | 18 | 2850 | 36.1% | 1.02 | 0.62 | 670 | 37.8% | 1.08 | -9.4% |
| atr_candle_breakout | DAX40 | `impulse=2.0,body=0.75,chandelier=2.0` | 18 | 805 | 38.9% | 1.15 | 0.71 | 227 | 36.1% | 0.92 | -14.1% |
| noise_band | DAX40 | `k=1.5,lookback_days=20,stop_mode=vwap,grid_min=30` | 48 | 2080 | 33.3% | 1.03 | 0.50 | 496 | 33.9% | 1.05 | -24.8% |
| atr_candle_breakout | GBPUSD | `impulse=2.0,body=0.75,chandelier=3.0` | 18 | 2238 | 36.9% | 1.05 | 0.58 | 552 | 33.2% | 0.83 | -18.5% |
| atr_candle_breakout | NDX100 | `impulse=1.5,body=0.75,chandelier=3.0` | 18 | 2063 | 35.5% | 0.98 | 0.56 | 511 | 32.7% | 0.94 | -21.4% |
| opening_range_breakout | SPX500 | `or_minutes=5,mode=first_candle,stop_atr_frac=0.25` | 18 | 2748 | 34.6% | 0.95 | 0.56 | 662 | 34.6% | 0.99 | -13.1% |
| opening_range_breakout | DAX40 | `or_minutes=30,mode=first_candle,stop_atr_frac=0.05` | 18 | 2869 | 10.8% | 1.04 | 0.24 | 719 | 8.8% | 0.82 | -13.3% |
| atr_candle_breakout | XAUUSD | `impulse=2.5,body=0.75,chandelier=4.0` | 18 | 732 | 33.9% | 1.01 | 0.51 | 183 | 38.3% | 0.99 | -9.6% |
| atr_candle_breakout | SPX500 | `impulse=2.5,body=0.75,chandelier=2.0` | 18 | 862 | 37.1% | 0.93 | 0.54 | 242 | 37.6% | 0.90 | -12.1% |
| multi_speed_momentum | XAUUSD | `speed=1.0,entry_z=1.5,trail_atr=4.0` | 27 | 5143 | 32.7% | 0.79 | 0.36 | 1251 | 31.4% | 0.81 | -40.2% |
| volatility_compression | XAUUSD | `bbw_pct=0.2,range_n=24,rr=3.0,use_squeeze=True` | 24 | 3892 | 31.0% | 0.90 | 0.58 | 1008 | 30.0% | 0.87 | -31.0% |
| intraday_mean_reversion | SPX500 | `entry_z=3.0,z_window=24,max_hold=12` | 12 | 24443 | 6.8% | 0.37 | 0.00 | 5606 | 6.3% | 0.36 | -76.2% |

## Vergleich mit den unbestätigten Quant-Möller-Referenzwerten

Die Referenzwerte sind unbestätigt, die Originalalgorithmen unbekannt. Es wurde **nicht** auf sie optimiert; sie stehen hier nur zum Vergleich.

| Studie | Markt | Referenz Trefferquote | Referenz PF | Referenz Trades | Eigene Dev Trefferquote | Eigener Dev PF | Eigene Dev Trades | Eigener Holdout PF |
|---|---|---|---|---|---|---|---|---|
| atr_candle_breakout | ETHUSD | 19.0% | 1.52 | 700 | 39.7% | 1.16 | 516 | 1.20 |
| noise_band | NDX100 | 48.0% | 1.35 | 4933 | 38.0% | 1.14 | 1507 | 1.15 |
| noise_band | BTCUSD | 48.0% | 1.35 | 4933 | 28.6% | 1.04 | 2002 | 0.69 |
| atr_candle_breakout | BTCUSD | 19.0% | 1.52 | 700 | 35.7% | 1.13 | 566 | 0.58 |
| atr_candle_breakout | EURUSD | 19.0% | 1.52 | 700 | 38.5% | 1.14 | 1339 | 1.02 |
| noise_band | SPX500 | 48.0% | 1.35 | 4933 | 39.7% | 1.10 | 1111 | 1.06 |
| atr_candle_breakout | DAX40 | 19.0% | 1.52 | 700 | 38.9% | 1.15 | 805 | 0.92 |
| noise_band | DAX40 | 48.0% | 1.35 | 4933 | 33.3% | 1.03 | 2080 | 1.05 |
| atr_candle_breakout | GBPUSD | 19.0% | 1.52 | 700 | 36.9% | 1.05 | 2238 | 0.83 |
| atr_candle_breakout | NDX100 | 19.0% | 1.52 | 700 | 35.5% | 0.98 | 2063 | 0.94 |
| atr_candle_breakout | XAUUSD | 19.0% | 1.52 | 700 | 33.9% | 1.01 | 732 | 0.99 |
| atr_candle_breakout | SPX500 | 19.0% | 1.52 | 700 | 37.1% | 0.93 | 862 | 0.90 |
| multi_speed_momentum | XAUUSD | 45.0% | 1.24 | 1634 | 32.7% | 0.79 | 5143 | 0.81 |
| volatility_compression | XAUUSD | 44.0% | 1.47 | – | 31.0% | 0.90 | 3892 | 0.87 |

## Kriterien je Studie

✓ = erfüllt, ✗ = nicht erfüllt. Schwellen: WF PSR ≥ 0,95, DSR ≥ 0,95, PBO < 0,5, Holdout PSR ≥ 0,90, Sharpe bei doppelten Kosten > 0.

| Studie | Markt | wf_oos_sharpe_positive | wf_psr | dsr | pbo | survives_costs_x2 | holdout_positive | holdout_psr |
|---|---|---|---|---|---|---|---|---|
| tsmom | MULTI_ASSET | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| atr_candle_breakout | ETHUSD | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ |
| noise_band | NDX100 | ✓ | ✓ | ✗ | ✓ | ✗ | ✓ | ✗ |
| overnight_drift | QQQ | ✓ | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| noise_band | BTCUSD | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| overnight_drift | SPY | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| atr_candle_breakout | BTCUSD | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| atr_candle_breakout | EURUSD | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ |
| noise_band | SPX500 | ✓ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ |
| pairs_trading | EUR_GBP | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ |
| opening_range_breakout | NDX100 | ✓ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ |
| atr_candle_breakout | DAX40 | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| pairs_trading | GLD_SPY | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| noise_band | DAX40 | ✗ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ |
| atr_candle_breakout | GBPUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| atr_candle_breakout | NDX100 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| pairs_trading | SPY_QQQ | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ |
| opening_range_breakout | SPX500 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| opening_range_breakout | DAX40 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| atr_candle_breakout | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| pairs_trading | BTC_ETH | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| atr_candle_breakout | SPX500 | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| multi_speed_momentum | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| volatility_compression | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| intraday_mean_reversion | SPX500 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
