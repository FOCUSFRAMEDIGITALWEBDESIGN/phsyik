# QUANT ENGINE — Automated Alpha Research Engine

QUANT ENGINE sucht systematisch nach statistischen Marktineffizienzen, baut daraus Handelsstrategien und
prüft sie mit einem realistischen, ereignisbasierten Backtester und einem strengen Validierungsprotokoll.

Märkte: S&P 500, Nasdaq 100, DAX, Gold (XAU/USD), EUR/USD, GBP/USD, Bitcoin, Ethereum. Auflösung 1 Minute bis
1 Tag.

> **Ausschließlich Paper Trading.** Es gibt keinen Code-Pfad für Echtgeld-Orders. Der optionale
> Alpaca-Adapter akzeptiert nur den Paper-Endpunkt.

## Aktueller Stand der Forschung

Kurzfassung (Details und alle Zahlen: [docs/RESULTS.md](docs/RESULTS.md),
Verlauf: [docs/RESEARCH_LOG.md](docs/RESEARCH_LOG.md)):

- **Keine** der getesteten Strategien erfüllt alle vorab festgelegten Kriterien (ACCEPT).
- Time-Series Momentum über 8 Märkte (Tagesdaten) besteht alle Entwicklungsprüfungen. Der Holdout bestätigt es
  aber nicht ausreichend (Holdout-PSR 0,82 < 0,90). Status: CANDIDATE.
- Alle Intraday-Strategien (Noise Band, Multi-Speed Momentum, Volatility Compression, ATR Candle Breakout,
  Opening Range Breakout, Mean Reversion u. a.) haben nach realistischen Kosten keinen robusten Vorteil und
  sind verworfen (REJECT).
- Der Paper-Trading-Modus bleibt deshalb im validierten Modus flach: Er handelt nur ereignisbasierte Studien
  mit ACCEPT oder CANDIDATE, und davon gibt es keine. TSMOM ist eine Tagesstudie und noch nicht an die
  Paper-Engine angebunden. Für Mechanik-Tests kann jede Studie
  ausdrücklich als „Mechanik-Test“ geladen werden. Das wird überall als solcher gekennzeichnet.

## Schnellstart

Voraussetzungen: Python ≥ 3.11, Node.js ≥ 20 (nur für das Dashboard).

```bash
pip install -e ".[dev]"            # optional: ".[dev,deep]" für das LSTM (PyTorch)

python -m quant_engine download    # Minutendaten (Hugging Face) und Yahoo-Tagesdaten laden
python -m quant_engine quality     # Plausibilitätsprüfung gegen Yahoo-Referenzkurse
python -m quant_engine all         # komplettes Forschungsprogramm (lange Laufzeit, viel RAM)

cd dashboard && npm install && npx vite build && cd ..
python -m quant_engine serve --port 8000   # API + Dashboard auf http://localhost:8000
```

Für die Entwicklung des Dashboards: `cd dashboard && npm run dev` (Vite leitet `/api` an Port 8000 weiter).

Tests: `python -m pytest tests -q`

## Befehle

| Befehl | Zweck |
|---|---|
| `download [--force]` | Daten laden und normalisieren (`data/`) |
| `quality [SYMBOL …]` | Tagesschlusskurse der Minutendaten gegen Yahoo prüfen → `results/data_quality.json` |
| `seasonality [SYMBOL …]` | Intraday-Saisonalität je Minute und Ereignisfenster |
| `analytics [SYMBOL …]` | Zeitreihen-Diagnostik (GARCH, EVT, Hurst, Varianzquotient, HMM, Kalman, OU …) |
| `scan [SYMBOL …]` | Bedingter Wahrscheinlichkeits-Scanner mit FDR-Kontrolle |
| `hypotheses [SYMBOL …]` | Validierte Scanner-Bedingungen als Strategien backtesten |
| `studies [--only …] [--instruments …] [--skip-existing]` | Ereignisbasierte Strategiestudien (Raster, Walk-Forward, PBO, DSR, Stress, Holdout) |
| `daily-studies` | TSMOM, Overnight Drift, Pairs auf Tagesdaten |
| `ml [SYMBOL …]` | Machine Learning mit Walk-Forward, Purging und Embargo |
| `regimes` | Welche Strategie funktioniert in welchem Regime? |
| `paper [--days N]` | Lokale Paper-Trading-Wiederholung über die letzten N Tage |
| `index` | `results/index.json` neu aufbauen |
| `serve [--port 8000]` | FastAPI und Dashboard |
| `all` | Alle Forschungsschritte nacheinander (inkl. `quality`) |

Umgebungsvariable `QE_WORKERS` begrenzt die Zahl paralleler Prozesse im Parameter-Raster (Standard 4).

## Aufbau

```
quant_engine/
  data/        Quellen, Bereinigung, Sessions, Kalender, Datenqualität (KNOWN_BAD_PERIODS)
  features/    Indikatoren (ATR, Bänder, Momentum, Efficiency Ratio …)
  backtest/    Ereignis-Backtester, Kennzahlen, Validierung (Holdout-Sperre, WF, PBO, DSR), Robustheit
  analytics/   Statistik, Zeitreihenmodelle, Bayes, Regime
  strategies/  Noise Band, Multi-Speed Momentum, Volatility Compression, ATR Breakout, ORB, Mean Reversion,
               Fix Reversal, Post-News Momentum, TSMOM, Overnight Drift, Pairs
  research/    Scanner, Merkmale, Saisonalität, Hypothesen-Engine, Studienkatalog, Regime-Studie
  ml/          Modelle und Walk-Forward-Protokoll
  paper/       Risikomanager, Kill Switch, lokaler Broker, Paper-Engine
  api/         FastAPI
dashboard/     React + TypeScript + Tailwind + Plotly (12 Bereiche, Dark Mode)
docs/          Methodik, Kosten, Research Log, Roadmap, Ergebnisse, Literatur
results/       Alle Ergebnisdateien (JSON/Parquet), Holdout-Register, Logs
scripts/       Generatoren für docs/RESULTS.md und docs/LITERATURE.md
tests/         pytest
```

## Dokumentation

| Datei | Inhalt |
|---|---|
| [docs/METHODOLOGY.md](docs/METHODOLOGY.md) | Prüfprotokoll, Kriterien, Scanner, ML, Regime |
| [docs/COST_MODEL.md](docs/COST_MODEL.md) | Spread, Slippage, Kommission, Finanzierung, Stresstests |
| [docs/RESULTS.md](docs/RESULTS.md) | Alle Ergebnisse, automatisch erzeugt |
| [docs/RESEARCH_LOG.md](docs/RESEARCH_LOG.md) | Fehler, Korrekturen, Erkenntnisse |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Stand und nächste Schritte |
| [docs/LITERATURE.md](docs/LITERATURE.md) | 55 Studien mit DOI und Prüfstatus |

## Daten und Grenzen

- Minutendaten: HistData (Indizes als CFD-Quotes, Gold, FX) und Binance (BTC, ETH) über Hugging-Face-Spiegel.
  Tagesdaten: Yahoo Finance. Die Daten sind nicht im Repository (`data/` ist ausgeschlossen).
- Keine Bid/Ask-Daten: Kosten sind modelliert und werden mit 2× und 3× gestresst.
- Kein Wirtschaftskalender: Makro-Fenster sind feste Uhrzeiten, Nachrichten werden über abnormale Bewegungen
  approximiert.
- Holdout-Kontaminationen sind im Register `results/holdout_registry.json` und im Dashboard offen
  ausgewiesen (Noise Band SPX500, Hypothesen XAUUSD, alle DAX-Studien).
