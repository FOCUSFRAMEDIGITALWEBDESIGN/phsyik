# Roadmap

Ziel: ein statistisch robuster, reproduzierbarer positiver Erwartungswert nach allen Kosten. Solange keine
Strategie das Prüfprotokoll besteht, handelt der Paper-Trading-Modus nicht.

## Stand

| Phase | Inhalt | Status |
|---|---|---|
| 0 | Datenbeschaffung (HistData, Binance, Yahoo), Bereinigung, Sessions, Zeitzonen-Korrektur | erledigt |
| 0b | Datenqualität: Abgleich gegen unabhängige Referenz, Ausschluss fehlerhafter Zeiträume | erledigt (RESEARCH_LOG 009) |
| 1 | Noise-Band-Prototyp (Zarattini, Aziz, Barbon 2024) mit VWAP-Stop, Vol-Scaling, dynamischen Exits | erledigt, verworfen |
| 2 | Validierung: Holdout-Sperre, Walk-Forward, CSCV-PBO, Deflated Sharpe, Bootstrap, Monte Carlo, Stresstests | erledigt |
| 3 | Analysemodule: Bayes, Tests, GARCH/EGARCH/GJR, Kalman, Fourier, OU, EVT, MI, Change-Points, Markov, HMM | erledigt |
| 4 | Strategiebibliothek: Multi-Speed Momentum, Volatility Compression, ATR Candle Breakout, ORB, Mean Reversion, Fix Reversal, Post-News Momentum, TSMOM, Overnight Drift, Pairs | erledigt, Ergebnisse in RESULTS.md |
| 5 | Bedingter Wahrscheinlichkeits-Scanner und Hypothesen-Engine | erledigt |
| 6 | Machine Learning (Logit, RF, XGBoost, LightGBM, LSTM, Quantil-Modelle) gegen einfache Benchmarks | erledigt |
| 7 | Regime-Analyse | erledigt |
| 8 | Paper Trading: lokaler Simulator, Risikomanager, Kill Switch, Journal | erledigt; Alpaca-Paper nicht erreichbar (Netzwerk) |
| 9 | Dashboard (12 Bereiche) und API | erledigt |
| 10 | Dokumentation und Literatur (55 Einträge, DOIs geprüft) | erledigt |

## Nächste Schritte (nach Priorität)

1. **Frischer Out-of-Sample-Test für TSMOM (CANDIDATE).** Der Holdout ist verbraucht. Der einzige saubere
   Test ist ein vorab registrierter Forward-Test: Konfiguration einfrieren (Lookback 126 Handelstage je Markt,
   Anpassung alle 5 Kalendertage, 10 % Vol-Ziel je Markt) und mindestens 12 Monate Paper Trading ohne Änderungen. Annahme- und
   Abbruchkriterien vor Beginn festlegen.
2. **Bessere Kostendaten.** Echte Bid/Ask-Daten (z. B. Tick-Daten eines Brokers) und Futures-Daten mit Volumen
   (ES, NQ, FDAX, GC). Damit lässt sich prüfen, ob die modellierten Kosten zu hoch oder zu niedrig sind. Das ist
   entscheidend für Noise Band NDX100: Dort ist der Brutto-Vorteil sichtbar, aber zu klein für die Kosten.
3. **Wirtschaftskalender.** Echte Zeitstempel von FOMC, CPI, NFP und EZB-Entscheidungen als CSV in
   `data/events/`. Damit Post-News-Momentum und die Makro-Fenster nur an echten Veröffentlichungstagen
   messen.
4. **FX-Carry.** TSMOM und FX-Strategien mit Zinsdifferential (Forward-Punkte oder Leitzinsen) rechnen.
5. **Alpaca-Paper-Anbindung.** Der Adapter ist vorhanden. In dieser Umgebung ist `paper-api.alpaca.markets`
   gesperrt; außerdem braucht es Paper-Zugangsdaten.
6. **Datenbereinigung SPX-CFD 2010–2019.** Eingefrorene Quotes erkennen und Tage mit zu hohem Anteil
   ausschließen (RESEARCH_LOG 002).
7. **Neue Hypothesen nur mit Vorab-Registrierung.** Jede neue Idee wird mit festem Raster und gezählter
   Versuchszahl in den Katalog aufgenommen. Die DSR-Deflation berücksichtigt alle bisherigen Versuche.

## Bewusst nicht umgesetzt

- **Temporal Fusion Transformer.** Laut Vorgabe nur bei nachgewiesenem OOS-Mehrwert einfacherer Modelle
  sinnvoll. Den gibt es nicht (siehe RESULTS.md, Abschnitt Machine Learning).
- **Optimierung auf die Quant-Möller-Referenzwerte.** Die Werte sind unbestätigt und die Algorithmen
  unbekannt. Sie dienen nur zum Vergleich.
- **Echtgeld-Handel.** Nicht vorgesehen.
