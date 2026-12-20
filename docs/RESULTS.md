# Studienergebnisse (automatisch erzeugt)

Erzeugt von `scripts/summarize_studies.py` aus `results/studies/*.json`. Alle Kennzahlen sind nach Kosten (Spread, Slippage, Kommission, Finanzierung). Sharpe annualisiert. *Dev* = Entwicklungsdaten (erste 80 %), *WF* = Walk-Forward-OOS innerhalb Dev, *Holdout* = letzte 20 %, genau einmal ausgewertet.

Anzahl Studien: **34** — ACCEPT: 0, CANDIDATE: 1, REJECT: 33

## Übersicht

| Studie | Markt | TF | Dev Sharpe | WF Sharpe | WF PSR | DSR | PBO | Kosten×2 Sharpe | Holdout Sharpe | Holdout PSR | Holdout Rendite | Urteil |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tsmom | MULTI_ASSET | 1d | 0.80 | 0.75 | 1.00 | 1.00 | 0.36 | 0.79 | 0.44 | 0.82 | 9.2% | **CANDIDATE (development evidence only; holdout not confirming)** |
| atr_candle_breakout | ETHUSD | 1h | 0.66 | 0.70 | 0.95 | 0.11 | 0.13 | 0.40 | 0.88 | 0.89 | 57.6% | **REJECT** |
| noise_band | NDX100 | 1m | 0.55 | 0.60 | 0.97 | 0.65 | 0.05 | -0.14 | 0.58 | 0.84 | 15.9% | **REJECT** |
| overnight_drift | QQQ | 1d | 0.32 | 0.59 | 0.99 | 0.87 | – | -0.20 | 0.18 | 0.66 | 8.4% | **REJECT** |
| noise_band | BTCUSD | 1m | 0.34 | 0.55 | 0.91 | 0.06 | 0.00 | -0.72 | -1.72 | 0.02 | -66.3% | **REJECT** |
| overnight_drift | SPY | 1d | 0.19 | 0.29 | 0.89 | 0.76 | – | -0.19 | 0.37 | 0.80 | 14.3% | **REJECT** |
| atr_candle_breakout | BTCUSD | 1h | 0.54 | 0.21 | 0.68 | 0.03 | 0.21 | 0.22 | -1.93 | 0.01 | -51.3% | **REJECT** |
| atr_candle_breakout | EURUSD | 1h | 0.38 | 0.14 | 0.72 | 0.40 | 0.24 | 0.07 | 0.09 | 0.58 | 1.2% | **REJECT** |
| atr_candle_breakout | DAX40 | 1h | 0.44 | 0.14 | 0.63 | 0.55 | 0.13 | 0.21 | 0.12 | 0.57 | 1.6% | **REJECT** |
| noise_band | SPX500 | 1m | 0.39 | 0.05 | 0.56 | 0.33 | 0.17 | -0.24 | 0.24 | 0.66 | 5.8% | **REJECT** |
| pairs_trading | EUR_GBP | 1d | 0.53 | 0.03 | 0.54 | 0.47 | 0.37 | 0.52 | 0.25 | 0.73 | 0.1% | **REJECT** |
| opening_range_breakout | NDX100 | 1m | 0.17 | 0.01 | 0.51 | 0.03 | 0.23 | -0.53 | 0.53 | 0.82 | 16.5% | **REJECT** |
| pairs_trading | GLD_SPY | 1d | 0.28 | -0.04 | 0.45 | 0.68 | 0.55 | 0.25 | 0.00 | 0.50 | 0.0% | **REJECT** |
| noise_band | DAX40 | 1m | 0.17 | -0.10 | 0.41 | 0.26 | 0.48 | -0.29 | -0.11 | 0.43 | -4.7% | **REJECT** |
| atr_candle_breakout | GBPUSD | 1h | 0.22 | -0.14 | 0.29 | 0.16 | 0.15 | -0.21 | -0.61 | 0.09 | -15.5% | **REJECT** |
| atr_candle_breakout | NDX100 | 1h | -0.00 | -0.17 | 0.31 | 0.19 | 0.44 | -0.47 | -0.25 | 0.34 | -12.5% | **REJECT** |
| opening_range_breakout | DAX40 | 1m | 0.31 | -0.17 | 0.34 | 0.22 | 0.40 | -0.47 | 0.36 | 0.72 | 4.3% | **REJECT** |
| pairs_trading | SPY_QQQ | 1d | 0.60 | -0.24 | 0.14 | 0.55 | 0.08 | 0.57 | 0.05 | 0.55 | 0.1% | **REJECT** |
| opening_range_breakout | SPX500 | 1m | -0.24 | -0.24 | 0.24 | 0.00 | 0.11 | -0.99 | -0.02 | 0.49 | -1.7% | **REJECT** |
| atr_candle_breakout | XAUUSD | 1h | 0.08 | -0.41 | 0.10 | 0.05 | 0.24 | -0.24 | -0.00 | 0.50 | -0.9% | **REJECT** |
| fix_reversal | GBPUSD | 1m | -0.48 | -0.69 | 0.00 | 0.00 | 0.24 | -1.16 | -0.81 | 0.03 | -5.3% | **REJECT** |
| fix_reversal | EURUSD | 1m | -0.47 | -0.87 | 0.00 | 0.00 | 0.52 | -1.40 | -1.10 | 0.01 | -3.5% | **REJECT** |
| atr_candle_breakout | SPX500 | 1h | -0.18 | -0.92 | 0.00 | 0.06 | 0.57 | -0.59 | -0.30 | 0.30 | -5.6% | **REJECT** |
| fix_reversal | XAUUSD | 1m | -0.38 | -0.99 | 0.00 | 0.00 | 0.01 | -0.99 | -0.73 | 0.08 | -1.1% | **REJECT** |
| pairs_trading | BTC_ETH | 1d | 0.41 | -1.02 | 0.01 | 0.41 | 0.55 | 0.37 | 0.00 | 0.50 | 0.0% | **REJECT** |
| multi_speed_momentum | XAUUSD | 15m | -1.26 | -1.04 | 0.00 | 0.00 | 0.00 | -2.63 | -1.40 | 0.01 | -37.1% | **REJECT** |
| volatility_compression | XAUUSD | 15m | -0.71 | -1.08 | 0.00 | 0.00 | 0.06 | -1.76 | -0.89 | 0.06 | -26.9% | **REJECT** |
| post_news_momentum | SPX500 | 1m | -0.67 | -1.49 | 0.00 | 0.00 | 0.01 | -1.61 | -1.21 | 0.01 | -27.2% | **REJECT** |
| post_news_momentum | EURUSD | 1m | -1.90 | -2.41 | 0.00 | 0.00 | 0.00 | -3.78 | -1.82 | 0.00 | -24.8% | **REJECT** |
| intraday_mean_reversion | XAUUSD | 5m | -7.04 | -4.34 | 0.00 | 0.00 | 0.47 | -4.46 | -34.79 | 0.00 | -100.0% | **REJECT** |
| post_news_momentum | XAUUSD | 1m | -3.42 | -4.38 | 0.00 | 0.00 | 0.00 | -6.42 | -1.55 | 0.00 | -25.1% | **REJECT** |
| intraday_mean_reversion | SPX500 | 5m | -8.21 | -8.48 | 0.00 | 0.00 | 0.00 | -10.92 | -7.51 | 0.00 | -76.0% | **REJECT** |
| intraday_mean_reversion | BTCUSD | 5m | -4.82 | 0.00 | 0.50 | 0.00 | 0.63 | -3.67 | -4.84 | 0.00 | -99.8% | **REJECT** |
| intraday_mean_reversion | EURUSD | 5m | -12.76 | -10.11 | 0.00 | 0.00 | 0.45 | -8.05 | -36.86 | 0.00 | -100.0% | **REJECT** |

## Trade-Statistik (ereignisbasierte Studien)

| Studie | Markt | Parameter | Trials | Dev Trades | Dev Trefferquote | Dev PF | PF ohne Top-5 % | Holdout Trades | Holdout Trefferquote | Holdout PF | Holdout MDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| atr_candle_breakout | ETHUSD | `impulse=2.5,body=0.75,chandelier=4.0` | 18 | 516 | 39.7% | 1.16 | 0.59 | 146 | 37.0% | 1.20 | -22.0% |
| noise_band | NDX100 | `k=1.5,lookback_days=20,stop_mode=band,grid_min=30` | 48 | 1507 | 38.0% | 1.14 | 0.65 | 355 | 43.4% | 1.15 | -12.1% |
| noise_band | BTCUSD | `k=2.0,lookback_days=14,stop_mode=band` | 12 | 2002 | 28.6% | 1.04 | 0.37 | 558 | 27.1% | 0.69 | -70.1% |
| atr_candle_breakout | BTCUSD | `impulse=2.5,body=0.75,chandelier=4.0` | 18 | 566 | 35.7% | 1.13 | 0.65 | 175 | 31.4% | 0.58 | -55.3% |
| atr_candle_breakout | EURUSD | `impulse=2.5,body=0.75,chandelier=3.0` | 18 | 1339 | 38.5% | 1.14 | 0.68 | 310 | 36.1% | 1.02 | -9.2% |
| atr_candle_breakout | DAX40 | `impulse=2.0,body=0.75,chandelier=2.0` | 18 | 607 | 39.0% | 1.15 | 0.73 | 261 | 37.2% | 1.03 | -9.1% |
| noise_band | SPX500 | `k=1.5,lookback_days=20,stop_mode=vwap,grid_min=60` | 48 | 1111 | 39.7% | 1.10 | 0.65 | 279 | 44.8% | 1.06 | -17.1% |
| opening_range_breakout | NDX100 | `or_minutes=30,mode=first_candle,stop_atr_frac=0.25` | 18 | 2850 | 36.1% | 1.02 | 0.62 | 670 | 37.8% | 1.08 | -9.4% |
| noise_band | DAX40 | `k=1.25,lookback_days=14,stop_mode=band,grid_min=60` | 48 | 1333 | 37.6% | 1.03 | 0.61 | 359 | 35.9% | 0.96 | -20.2% |
| atr_candle_breakout | GBPUSD | `impulse=2.0,body=0.75,chandelier=3.0` | 18 | 2238 | 36.9% | 1.05 | 0.58 | 552 | 33.2% | 0.83 | -18.5% |
| atr_candle_breakout | NDX100 | `impulse=1.5,body=0.75,chandelier=3.0` | 18 | 2063 | 35.5% | 0.98 | 0.56 | 511 | 32.7% | 0.94 | -21.4% |
| opening_range_breakout | DAX40 | `or_minutes=30,mode=first_candle,stop_atr_frac=0.05` | 18 | 2167 | 10.3% | 1.07 | 0.24 | 546 | 12.3% | 1.09 | -6.6% |
| opening_range_breakout | SPX500 | `or_minutes=5,mode=first_candle,stop_atr_frac=0.25` | 18 | 2748 | 34.6% | 0.95 | 0.56 | 662 | 34.6% | 0.99 | -13.1% |
| atr_candle_breakout | XAUUSD | `impulse=2.5,body=0.75,chandelier=4.0` | 18 | 732 | 33.9% | 1.01 | 0.51 | 183 | 38.3% | 0.99 | -9.6% |
| fix_reversal | GBPUSD | `pre=60,hold=60,min_move_sd=1.5` | 27 | 1381 | 48.7% | 0.84 | 0.55 | 381 | 49.3% | 0.77 | -6.9% |
| fix_reversal | EURUSD | `pre=60,hold=15,min_move_sd=1.5` | 27 | 1321 | 49.1% | 0.83 | 0.54 | 383 | 46.0% | 0.71 | -4.2% |
| atr_candle_breakout | SPX500 | `impulse=2.5,body=0.75,chandelier=2.0` | 18 | 862 | 37.1% | 0.93 | 0.54 | 242 | 37.6% | 0.90 | -12.1% |
| fix_reversal | XAUUSD | `anchor=gold_am_fix,pre=30,hold=30,min_move_sd=1.5` | 36 | 198 | 46.5% | 0.73 | 0.42 | 39 | 35.9% | 0.53 | -1.2% |
| multi_speed_momentum | XAUUSD | `speed=1.0,entry_z=1.5,trail_atr=4.0` | 27 | 5143 | 32.7% | 0.79 | 0.36 | 1251 | 31.4% | 0.81 | -40.2% |
| volatility_compression | XAUUSD | `bbw_pct=0.2,range_n=24,rr=3.0,use_squeeze=True` | 24 | 3892 | 31.0% | 0.90 | 0.58 | 1008 | 30.0% | 0.87 | -31.0% |
| post_news_momentum | SPX500 | `z=7.0,delay=5,hold=60,direction=follow` | 24 | 4217 | 42.6% | 0.86 | 0.46 | 1193 | 41.9% | 0.77 | -28.2% |
| post_news_momentum | EURUSD | `z=7.0,delay=1,hold=60,direction=fade` | 24 | 12318 | 46.0% | 0.78 | 0.41 | 2988 | 40.9% | 0.78 | -26.9% |
| intraday_mean_reversion | XAUUSD | `entry_z=2.0,z_window=12,max_hold=6` | 12 | 76902 | 5.4% | 0.16 | 0.00 | 98462 | 5.1% | 0.14 | -100.0% |
| post_news_momentum | XAUUSD | `z=7.0,delay=5,hold=60,direction=fade` | 24 | 9824 | 41.9% | 0.66 | 0.27 | 1311 | 46.8% | 0.78 | -27.5% |
| intraday_mean_reversion | SPX500 | `entry_z=3.0,z_window=24,max_hold=12` | 12 | 24443 | 6.8% | 0.37 | 0.00 | 5606 | 6.3% | 0.36 | -76.2% |
| intraday_mean_reversion | BTCUSD | `entry_z=2.0,z_window=12,max_hold=6` | 12 | 26437 | 6.4% | 0.26 | 0.00 | 4950 | 5.0% | 0.07 | -99.8% |
| intraday_mean_reversion | EURUSD | `entry_z=2.0,z_window=12,max_hold=6` | 12 | 309361 | 5.6% | 0.27 | 0.00 | 162258 | 5.1% | 0.18 | -100.0% |

## Vergleich mit den unbestätigten Quant-Möller-Referenzwerten

Die Referenzwerte sind unbestätigt, die Originalalgorithmen unbekannt. Es wurde **nicht** auf sie optimiert; sie stehen hier nur zum Vergleich.

| Studie | Markt | Referenz Trefferquote | Referenz PF | Referenz Trades | Eigene Dev Trefferquote | Eigener Dev PF | Eigene Dev Trades | Eigener Holdout PF |
|---|---|---|---|---|---|---|---|---|
| atr_candle_breakout | ETHUSD | 19.0% | 1.52 | 700 | 39.7% | 1.16 | 516 | 1.20 |
| noise_band | NDX100 | 48.0% | 1.35 | 4933 | 38.0% | 1.14 | 1507 | 1.15 |
| noise_band | BTCUSD | 48.0% | 1.35 | 4933 | 28.6% | 1.04 | 2002 | 0.69 |
| atr_candle_breakout | BTCUSD | 19.0% | 1.52 | 700 | 35.7% | 1.13 | 566 | 0.58 |
| atr_candle_breakout | EURUSD | 19.0% | 1.52 | 700 | 38.5% | 1.14 | 1339 | 1.02 |
| atr_candle_breakout | DAX40 | 19.0% | 1.52 | 700 | 39.0% | 1.15 | 607 | 1.03 |
| noise_band | SPX500 | 48.0% | 1.35 | 4933 | 39.7% | 1.10 | 1111 | 1.06 |
| noise_band | DAX40 | 48.0% | 1.35 | 4933 | 37.6% | 1.03 | 1333 | 0.96 |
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
| atr_candle_breakout | DAX40 | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ |
| noise_band | SPX500 | ✓ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ |
| pairs_trading | EUR_GBP | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ |
| opening_range_breakout | NDX100 | ✓ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ |
| pairs_trading | GLD_SPY | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| noise_band | DAX40 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| atr_candle_breakout | GBPUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| atr_candle_breakout | NDX100 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| opening_range_breakout | DAX40 | ✗ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ |
| pairs_trading | SPY_QQQ | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ |
| opening_range_breakout | SPX500 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| atr_candle_breakout | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| fix_reversal | GBPUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| fix_reversal | EURUSD | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| atr_candle_breakout | SPX500 | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| fix_reversal | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| pairs_trading | BTC_ETH | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| multi_speed_momentum | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| volatility_compression | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| post_news_momentum | SPX500 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| post_news_momentum | EURUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| intraday_mean_reversion | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| post_news_momentum | XAUUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| intraday_mean_reversion | SPX500 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| intraday_mean_reversion | BTCUSD | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| intraday_mean_reversion | EURUSD | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |

## Bedingter Wahrscheinlichkeits-Scanner

Nur Entwicklungsdaten. Entdeckung/Validierung zeitlich getrennt. BH-FDR über alle Tests. *Validiert* = BH-signifikant in der Entdeckung, gleiches Vorzeichen und p < 0,05 in der Validierung, EV nach Round-Trip-Kosten in beiden Teilen positiv.

| Markt | Dev-Ende | Split | Stichproben | Tests | BH-signifikant (Entdeckung) | Validiert | Round Trip (bp) |
|---|---|---|---|---|---|---|---|
| SPX500 | 2022-05-06 | 2017-10-04 | 213551 | 5243 | 7 | 0 | 2.60 |
| NDX100 | 2022-05-06 | 2017-10-04 | 223020 | 5238 | 2 | 0 | 2.80 |
| DAX40 | 2019-07-29 | 2016-01-29 | 223402 | 5635 | 8 | 1 | 2.00 |
| XAUUSD | 2022-01-05 | 2016-11-14 | 902084 | 9648 | 590 | 0 | 3.54 |
| EURUSD | 2020-04-30 | 2012-06-21 | 1328178 | 9763 | 1852 | 25 | 1.17 |
| GBPUSD | 2020-04-29 | 2012-06-20 | 1305107 | 9762 | 1552 | 5 | 1.37 |
| BTCUSD | 2024-10-26 | 2021-12-10 | 754816 | 11457 | 1133 | 1 | 13.00 |
| ETHUSD | 2024-10-26 | 2021-12-10 | 754816 | 11457 | 528 | 0 | 14.50 |

## Hypothesen-Engine

Validierte Scanner-Bedingungen werden als Regeln realistisch gebacktestet; DSR über *alle* gescannten Tests.

| Markt | Hypothese | Dev Sharpe | Dev Trades | Dev PF | Kosten×2 Sharpe | DSR | Holdout Sharpe | Holdout PSR | Urteil |
|---|---|---|---|---|---|---|---|---|---|
| SPX500 | keine validierte Bedingung (5243 Tests) | – | – | – | – | – | – | – | – |
| NDX100 | keine validierte Bedingung (5238 Tests) | – | – | – | – | – | – | – | – |
| DAX40 | `mom60&xasset_mom60=H&L -> short 60m` | 0.62 | 1434 | 1.15 | 0.04 | 0.03 | 1.86 | 1.00 | **REJECT** |
| XAUUSD | keine validierte Bedingung (9648 Tests) | – | – | – | – | – | – | – | – |
| EURUSD | `hour&trend_er=6&H -> short 120m` | 0.31 | 4119 | 1.07 | -0.56 | 0.01 | -1.02 | 0.01 | **REJECT** |
| EURUSD | `hour&range_atr=12&H -> long 120m` | -0.15 | 2914 | 0.96 | -0.92 | 0.00 | -0.33 | 0.23 | **REJECT** |
| EURUSD | `hour&mom60=6&L -> short 120m` | 0.54 | 3566 | 1.12 | -0.28 | 0.08 | -0.49 | 0.14 | **REJECT** |
| EURUSD | `hour&mom60=17&H -> short 120m` | 0.43 | 2109 | 1.13 | -1.07 | 0.03 | -2.11 | 0.00 | **REJECT** |
| EURUSD | `hour&mom30=6&H -> short 120m` | 0.35 | 3984 | 1.07 | -0.49 | 0.01 | -0.67 | 0.06 | **REJECT** |
| EURUSD | `hour&xasset_mom60=6&L -> short 120m` | 0.28 | 3668 | 1.06 | -0.58 | 0.00 | -0.51 | 0.12 | **REJECT** |
| EURUSD | `hour&mom30=1&H -> short 120m` | -0.33 | 3546 | 0.93 | -1.17 | 0.00 | -0.95 | 0.02 | **REJECT** |
| EURUSD | `hour&range_atr=5&L -> short 120m` | 0.48 | 2997 | 1.12 | -0.35 | 0.05 | -0.42 | 0.17 | **REJECT** |
| EURUSD | `session&mom60=off&H -> short 120m` | -0.48 | 10392 | 0.94 | -2.50 | 0.00 | -1.68 | 0.00 | **REJECT** |
| EURUSD | `hour&mom60=2&H -> short 120m` | 0.17 | 3311 | 1.03 | -0.51 | 0.00 | -0.84 | 0.03 | **REJECT** |
| EURUSD | `hour&rvol_pct=5&M -> short 120m` | 0.37 | 3542 | 1.07 | -0.52 | 0.01 | -0.42 | 0.17 | **REJECT** |
| EURUSD | `hour&range_atr=6&H -> short 120m` | 0.38 | 4579 | 1.07 | -0.57 | 0.02 | -0.43 | 0.16 | **REJECT** |
| GBPUSD | `hour&mom60=17&H -> short 120m` | 0.58 | 2127 | 1.19 | -1.19 | 0.09 | -1.83 | 0.00 | **REJECT** |
| GBPUSD | `hour&gap=1&L -> short 120m` | 0.26 | 1593 | 1.08 | -0.48 | 0.00 | -0.23 | 0.30 | **REJECT** |
| GBPUSD | `hour&range_atr=12&H -> long 120m` | -0.20 | 2803 | 0.95 | -1.16 | 0.00 | -0.68 | 0.06 | **REJECT** |
| GBPUSD | `session&shock15=newyork&1 -> long 120m` | -0.36 | 3480 | 0.92 | -1.40 | 0.00 | -0.67 | 0.07 | **REJECT** |
| GBPUSD | `session&mom60=off&H -> short 120m` | -0.57 | 10483 | 0.92 | -2.98 | 0.00 | -2.36 | 0.00 | **REJECT** |
| BTCUSD | `hour&shock15=20&1 -> long 120m` | 0.41 | 829 | 1.10 | -0.41 | 0.00 | -0.70 | 0.17 | **REJECT** |
| ETHUSD | keine validierte Bedingung (11457 Tests) | – | – | – | – | – | – | – | – |

## Intraday-Ereignisfenster

Entwicklungsdaten. Fenster an jedem Handelstag zur angegebenen Uhrzeit (kein Wirtschaftskalender). *Fortsetzung* = Anteil der Tage, an denen die 60-Minuten-Rendite nach dem Anker dasselbe Vorzeichen hat wie die 30 Minuten davor; Binomialtest gegen 50 %. Mittelwert und t-Wert der Rendite 60 Minuten nach dem Anker (brutto, vor Kosten).

| Markt | Anker | Tage | Ø Rendite +60 min (bp) | t | Fortsetzung | p (binomial) | signifikante Minuten (BH) |
|---|---|---|---|---|---|---|---|
| SPX500 | ny_open | 2515 | -0.22 | -0.28 | 52.7% | 0.008 | 16 |
| SPX500 | us_macro_0830 | 1945 | 0.42 | 0.73 | 50.9% | 0.448 | 16 |
| SPX500 | us_macro_1000 | 2716 | -1.01 | -1.56 | 49.1% | 0.383 | 16 |
| SPX500 | fomc_1400 | 2107 | 0.11 | 0.17 | 48.7% | 0.282 | 16 |
| NDX100 | ny_open | 2903 | 0.81 | 0.86 | 52.6% | 0.005 | 16 |
| NDX100 | us_macro_0830 | 2871 | 0.12 | 0.26 | 50.3% | 0.789 | 16 |
| NDX100 | us_macro_1000 | 2912 | -0.83 | -1.06 | 51.0% | 0.304 | 16 |
| NDX100 | fomc_1400 | 2780 | 0.55 | 0.95 | 48.1% | 0.052 | 16 |
| DAX40 | xetra_open | 2065 | 0.04 | 0.04 | 50.0% | 1.000 | 7 |
| DAX40 | london_open | 2065 | 0.04 | 0.04 | 50.0% | 1.000 | 7 |
| DAX40 | ny_open | 2198 | -1.61 | -1.89 | 49.6% | 0.760 | 7 |
| DAX40 | us_macro_0830 | 2190 | -0.86 | -1.33 | 50.0% | 1.000 | 7 |
| XAUUSD | london_open | 3293 | 0.09 | 0.24 | 49.5% | 0.587 | 21 |
| XAUUSD | gold_am_fix | 3295 | 1.30 | 4.54 | 47.7% | 0.010 | 21 |
| XAUUSD | gold_pm_fix | 3301 | 2.00 | 3.67 | 46.7% | 0.000 | 21 |
| XAUUSD | ny_open | 3299 | -0.34 | -0.54 | 50.0% | 0.986 | 21 |
| XAUUSD | us_macro_0830 | 3297 | -0.57 | -1.05 | 48.6% | 0.103 | 21 |
| XAUUSD | wmr_fx_fix | 3265 | 0.64 | 1.49 | 48.0% | 0.027 | 21 |
| EURUSD | london_open | 4448 | -0.00 | -0.00 | 49.6% | 0.621 | 36 |
| EURUSD | ny_open | 4786 | 0.27 | 0.95 | 49.9% | 0.952 | 36 |
| EURUSD | us_macro_0830 | 4720 | 0.02 | 0.06 | 48.5% | 0.052 | 36 |
| EURUSD | wmr_fx_fix | 4569 | 0.59 | 2.60 | 49.9% | 0.867 | 36 |
| GBPUSD | london_open | 4613 | -0.39 | -1.64 | 48.2% | 0.021 | 21 |
| GBPUSD | ny_open | 4798 | -0.16 | -0.63 | 49.6% | 0.583 | 21 |
| GBPUSD | us_macro_0830 | 4749 | 0.14 | 0.57 | 49.0% | 0.185 | 21 |
| GBPUSD | wmr_fx_fix | 4512 | 0.44 | 1.98 | 49.1% | 0.230 | 21 |
| BTCUSD | london_open | 2615 | 1.75 | 1.09 | 47.5% | 0.010 | 2 |
| BTCUSD | ny_open | 2622 | -0.80 | -0.42 | 47.4% | 0.008 | 2 |
| BTCUSD | us_macro_0830 | 2620 | 0.68 | 0.40 | 50.0% | 1.000 | 2 |
| ETHUSD | london_open | 2615 | 0.34 | 0.18 | 49.1% | 0.397 | 1 |
| ETHUSD | ny_open | 2622 | -1.87 | -0.82 | 48.7% | 0.209 | 1 |
| ETHUSD | us_macro_0830 | 2620 | 0.48 | 0.24 | 49.3% | 0.467 | 1 |

## Zeitreihen-Diagnostik (Tagesrenditen, Entwicklungsdaten)

| Markt | Tage | Vol p.a. | Schiefe | Exz. Kurtosis | VR(5) p | Hurst | LB(10) p Rendite | LB(10) p Rendite² | bestes Vol-Modell (AIC) | EVT ξ links | VaR 99 % (EVT) | ES 99 % (EVT) | Fourier p | Markov p (Unabh.) | MI p | P(μ>0) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SPX500 | 2882 | 17.1% | -0.77 | 14.0 | 0.22 | 0.42 | 0.000 | 0.000 | GJR | 0.18 | 3.3% | 4.6% | 0.25 | 0.00 | 0.01 | 0.98 |
| NDX100 | 2882 | 20.0% | -0.60 | 7.8 | 0.08 | 0.41 | 0.000 | 0.000 | GJR | 0.13 | 3.7% | 5.0% | 0.45 | 0.00 | 0.02 | 1.00 |
| DAX40 | 2194 | 19.2% | -0.31 | 2.8 | 0.93 | 0.46 | 0.017 | 0.000 | GJR | 0.08 | 3.4% | 4.4% | 1.00 | 0.00 | 0.11 | 0.86 |
| XAUUSD | 3312 | 15.5% | -0.62 | 5.6 | 0.87 | 0.47 | 0.972 | 0.000 | GJR | 0.18 | 2.8% | 3.8% | 0.61 | 0.47 | 0.37 | 0.89 |
| EURUSD | 5095 | 9.6% | 0.01 | 1.7 | 0.51 | 0.51 | 0.437 | 0.000 | GARCH | -0.19 | 1.6% | 1.9% | 0.56 | 0.01 | 1.00 | 0.64 |
| GBPUSD | 5095 | 9.3% | -0.78 | 10.4 | 0.28 | 0.49 | 0.016 | 0.000 | GJR | 0.26 | 1.5% | 2.2% | 0.20 | 0.02 | 0.30 | 0.34 |
| BTCUSD | 2626 | 72.4% | -0.99 | 14.8 | 0.84 | 0.55 | 0.010 | 0.000 | GARCH | 0.24 | 10.7% | 15.3% | 0.98 | 0.00 | 0.01 | 0.92 |
| ETHUSD | 2626 | 91.5% | -1.00 | 12.3 | 0.73 | 0.53 | 0.000 | 0.000 | GARCH | 0.24 | 13.8% | 20.2% | 0.09 | 0.00 | 0.01 | 0.80 |

## Machine Learning (Walk-Forward, 60-Minuten-Horizont, Entwicklungsdaten)

Log-Loss gegen die Basisrate (Diebold-Mariano). *Mehrwert* verlangt DM-p < 0,05, niedrigeren Log-Loss **und** positive kostenbereinigte Sharpe der Handelsregel (|p − 0,5| > 0,02).

| Markt | Modell | Log-Loss | AUC | Trefferquote | DM p | Trades | Ø netto (bp) | Sharpe netto | Mehrwert |
|---|---|---|---|---|---|---|---|---|---|
| SPX500 | base_rate | 0.6907 | 0.491 | 53.5% | – | 47621 | -2.36 | -3.06 | – |
| SPX500 | momentum_logit | 0.6907 | 0.491 | 53.5% | 0.653 | 47601 | -2.36 | -3.05 | nein |
| SPX500 | logistic | 0.6907 | 0.506 | 53.7% | 0.967 | 39251 | -2.10 | -2.81 | nein |
| SPX500 | random_forest | 0.6904 | 0.514 | 53.5% | 0.266 | 40136 | -2.17 | -2.99 | nein |
| SPX500 | xgboost | 0.6919 | 0.511 | 53.1% | 0.015 | 36500 | -2.13 | -2.98 | nein |
| SPX500 | lightgbm | 0.6939 | 0.512 | 52.7% | 0.000 | 36308 | -2.04 | -2.87 | nein |
| SPX500 | lstm | 0.6907 | 0.510 | 53.7% | 0.867 | 39033 | -2.09 | -2.79 | nein |
| SPX500 | Quantil-LightGBM | Abdeckung 10–90 %: 81.0% | IC(q50): 0.021 | Ø Intervall: 57.33 bp | | | | | |
| NDX100 | base_rate | 0.6905 | 0.495 | 53.7% | – | 50809 | -2.65 | -2.92 | – |
| NDX100 | momentum_logit | 0.6905 | 0.498 | 53.7% | 0.961 | 50236 | -2.66 | -2.95 | nein |
| NDX100 | logistic | 0.6905 | 0.511 | 53.5% | 0.976 | 38933 | -2.42 | -2.64 | nein |
| NDX100 | random_forest | 0.6904 | 0.514 | 53.4% | 0.545 | 38579 | -2.57 | -2.97 | nein |
| NDX100 | xgboost | 0.6921 | 0.512 | 52.9% | 0.003 | 37764 | -2.33 | -2.65 | nein |
| NDX100 | lightgbm | 0.6943 | 0.512 | 52.8% | 0.000 | 38686 | -2.30 | -2.77 | nein |
| NDX100 | lstm | 0.6902 | 0.513 | 53.7% | 0.379 | 37521 | -2.11 | -2.25 | nein |
| NDX100 | Quantil-LightGBM | Abdeckung 10–90 %: 79.3% | IC(q50): 0.021 | Ø Intervall: 67.67 bp | | | | | |
| DAX40 | base_rate | 0.6930 | 0.489 | 51.1% | – | 0 | 0.00 | 0.00 | – |
| DAX40 | momentum_logit | 0.6929 | 0.507 | 51.1% | 0.389 | 3112 | -1.84 | -0.59 | nein |
| DAX40 | logistic | 0.6926 | 0.517 | 51.1% | 0.169 | 15618 | -1.26 | -1.16 | nein |
| DAX40 | random_forest | 0.6920 | 0.523 | 51.6% | 0.000 | 20966 | -1.59 | -2.17 | nein |
| DAX40 | xgboost | 0.6925 | 0.524 | 51.6% | 0.307 | 30292 | -1.62 | -2.61 | nein |
| DAX40 | lightgbm | 0.6942 | 0.521 | 51.6% | 0.126 | 33583 | -1.67 | -2.95 | nein |
| DAX40 | lstm | 0.6929 | 0.513 | 51.0% | 0.467 | 12994 | -1.79 | -1.50 | nein |
| DAX40 | Quantil-LightGBM | Abdeckung 10–90 %: 82.0% | IC(q50): 0.034 | Ø Intervall: 65.49 bp | | | | | |
| XAUUSD | base_rate | 0.6933 | 0.492 | 50.0% | – | 0 | 0.00 | 0.00 | – |
| XAUUSD | momentum_logit | 0.6926 | 0.525 | 51.6% | 0.000 | 53805 | -3.36 | -5.80 | nein |
| XAUUSD | logistic | 0.6925 | 0.524 | 51.4% | 0.000 | 89760 | -3.16 | -7.59 | nein |
| XAUUSD | random_forest | 0.6916 | 0.531 | 52.1% | 0.000 | 120866 | -3.07 | -9.54 | nein |
| XAUUSD | xgboost | 0.6921 | 0.531 | 52.1% | 0.000 | 144728 | -3.02 | -10.75 | nein |
| XAUUSD | lightgbm | 0.6922 | 0.531 | 52.2% | 0.000 | 148444 | -3.01 | -11.11 | nein |
| XAUUSD | lstm | 0.6921 | 0.531 | 52.1% | 0.000 | 143957 | -3.12 | -9.94 | nein |
| XAUUSD | Quantil-LightGBM | Abdeckung 10–90 %: 83.2% | IC(q50): 0.051 | Ø Intervall: 40.18 bp | | | | | |
| EURUSD | base_rate | 0.6931 | 0.499 | 50.3% | – | 0 | 0.00 | 0.00 | – |
| EURUSD | momentum_logit | 0.6926 | 0.525 | 51.8% | 0.000 | 35635 | -1.19 | -1.90 | nein |
| EURUSD | logistic | 0.6924 | 0.525 | 51.8% | 0.000 | 103323 | -0.96 | -3.18 | nein |
| EURUSD | random_forest | 0.6910 | 0.537 | 52.6% | 0.000 | 183544 | -0.66 | -3.28 | nein |
| EURUSD | xgboost | 0.6911 | 0.537 | 52.6% | 0.000 | 228035 | -0.66 | -3.77 | nein |
| EURUSD | lightgbm | 0.6912 | 0.538 | 52.6% | 0.000 | 237599 | -0.65 | -3.88 | nein |
| EURUSD | lstm | 0.6917 | 0.531 | 52.2% | 0.000 | 200746 | -0.80 | -3.81 | nein |
| EURUSD | Quantil-LightGBM | Abdeckung 10–90 %: 83.1% | IC(q50): 0.060 | Ø Intervall: 27.53 bp | | | | | |

## Regime-Analyse (Entwicklungsdaten, Regime um einen Tag verzögert)

311 Zellen (Studie × Regime). Signifikant positive Zellen nach BH-Korrektur (Mittelwert ≠ 0): **11**.

| Studie | Markt | Dimension | Regime | Tage | Ø Tagesrendite (bp) | Sharpe | p (BH) |
|---|---|---|---|---|---|---|---|
| atr_candle_breakout | BTCUSD | vol | low | 957 | 18.36 | 1.76 | 0.004 |
| atr_candle_breakout | DAX40 | vol | normal | 634 | 5.64 | 1.73 | 0.027 |
| atr_candle_breakout | BTCUSD | hmm | 0.0 | 1229 | 15.16 | 1.58 | 0.003 |
| atr_candle_breakout | ETHUSD | vol | low | 941 | 17.38 | 1.41 | 0.028 |
| noise_band | BTCUSD | vol | low | 957 | 20.02 | 1.41 | 0.027 |
| tsmom | MULTI_ASSET | hmm | 1.0 | 2272 | 1.95 | 1.26 | 0.001 |
| tsmom | MULTI_ASSET | vol | normal | 1872 | 1.61 | 1.08 | 0.016 |
| tsmom | MULTI_ASSET | trend | sideways | 4729 | 1.60 | 1.01 | 0.000 |
| tsmom | MULTI_ASSET | vol | low | 2043 | 1.32 | 0.97 | 0.025 |
| tsmom | MULTI_ASSET | shock | False | 5558 | 1.26 | 0.79 | 0.001 |
| pairs_trading | SPY_QQQ | shock | False | 5293 | 0.21 | 0.57 | 0.037 |
