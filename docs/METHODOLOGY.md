# Methodik

Dieses Dokument beschreibt das Prüfprotokoll von QUANT ENGINE. Ziel ist nicht eine möglichst gute Backtest-Kurve,
sondern die Frage, ob nach allen Kosten ein **statistisch robuster, reproduzierbarer positiver Erwartungswert**
übrig bleibt. Ergebnisse: [RESULTS.md](RESULTS.md). Verlauf und Fehler: [RESEARCH_LOG.md](RESEARCH_LOG.md).
Kosten: [COST_MODEL.md](COST_MODEL.md). Quellen: [LITERATURE.md](LITERATURE.md).

## 1. Daten

| Markt | Quelle | Auflösung | Zeitraum (geladen) | Hinweise |
|---|---|---|---|---|
| SPX500, NDX100, DAX40 | HistData (Index-CFD-Quotes) über Hugging Face `elthariel/histdata_fx_1m` | 1 Minute | ab 2010/2011 | Bid-Quotes, kein Volumen |
| XAUUSD, EURUSD, GBPUSD | HistData über Hugging Face | 1 Minute | ab 2010 | Bid-Quotes, kein Volumen |
| BTCUSD, ETHUSD | Binance-Spot-Klines (Hugging Face `humblefool06`) | 1 Minute | ab 2017 | Handelsvolumen vorhanden |
| Tagesdaten | Yahoo Finance (SPY, QQQ, ^GDAXI, GLD, GC=F, FX, BTC-USD, ETH-USD, ^VIX, ^IRX, TLT) | 1 Tag | ab 2000 bzw. Listing | dividendenbereinigt |

Abgeleitete Auflösungen (5m, 15m, 1h) werden aus den 1-Minuten-Bars aggregiert. Gespeichert als Parquet,
abgefragt mit DuckDB. Direkte Downloads von Dukascopy, Stooq, Alpaca und Binance sind in dieser Umgebung
gesperrt, deshalb die Spiegel auf Hugging Face.

Zeitzonen und Datenqualität (Details in RESEARCH_LOG 001 und 002):

- HistData-Zeitstempel sind nicht EST ohne Sommerzeit, wie dokumentiert, sondern verhalten sich wie New York + 5 h
  (bzw. Berlin − 1 h für GRXEUR). Das wurde empirisch an den Eröffnungssprüngen geprüft und korrigiert.
- Feiertage und Tage mit unvollständiger Session werden über einen Kalender entfernt. Die SPX-CFD-Daten
  enthalten 2010–2019 eingefrorene Quotes außerhalb der Kernzeit und Lücken 2023.

## 2. Trennung von Entwicklungs- und Testdaten

- Pro Instrument werden die **letzten 20 % der Handelstage** als finaler Testdatensatz (Holdout) reserviert
  (`validation.holdout_boundary`).
- Alle Forschung (Scanner, Saisonalität, Hypothesen, ML, Regime, Parameterwahl) nutzt nur die ersten 80 %.
- Der `HoldoutGuard` (`results/holdout_registry.json`) erlaubt pro (Studie, Instrument) genau **eine**
  Auswertung. Er speichert den Konfigurations-Hash. Eine zweite Auswertung mit anderer Konfiguration markiert
  den Holdout als **kontaminiert** und wird im Dashboard angezeigt.
- Zwei Einträge sind kontaminiert und offen ausgewiesen: Noise Band SPX500 (Holdout vor Einführung des Guards
  gesehen) und Hypothesen-Engine XAUUSD (Neuauswertung nach Bugfix, RESEARCH_LOG 005).

## 3. Backtester

Ereignisbasiert, Bar für Bar (`quant_engine/backtest/engine.py`):

- Entscheidung nach dem Schluss von Bar *i* mit nur bis dahin verfügbaren Informationen. Ausführung zur Eröffnung
  von Bar *i + 1 + Latenz*. Damit ist Look-ahead strukturell ausgeschlossen.
- Stops und Ziele innerhalb der Bar. Lücken werden zum schlechteren Eröffnungskurs gefüllt. Berühren Stop und
  Ziel dieselbe Bar, gilt der Stop als zuerst ausgelöst (konservativ).
- Intraday-Strategien schließen zum Sessionende. Spread nach Tageszeit, Slippage, Kommission, Finanzierung,
  Liquiditätsgrenze 5 % des Bar-Volumens (wo vorhanden). Siehe [COST_MODEL.md](COST_MODEL.md).
- Tagesstrategien (TSMOM, Overnight Drift, Pairs) laufen vektorisiert: Gewichte am Schluss von Tag *t*,
  angewendet auf die Rendite von *t + 1*, Kosten auf den Umsatz.

## 4. Studienprotokoll (jede Strategie, jedes Instrument)

`quant_engine/backtest/study.py`:

1. **Parameter-Raster** nur auf Entwicklungsdaten. Die Rastergröße wird vorab festgelegt und als Anzahl der
   Versuche gezählt.
2. **Walk-Forward** innerhalb der Entwicklungsdaten: 756 Handelstage Training, 252 Tage Test, rollierend.
   Pro Fenster wird die Konfiguration mit der besten In-Sample-Sharpe gewählt. Die OOS-Abschnitte werden zu einer
   Renditereihe verbunden.
3. **PBO** (Probability of Backtest Overfitting) per CSCV mit S = 16 Blöcken (12 870 Kombinationen)
   ([Bailey, Borwein, López de Prado, Zhu 2017](https://doi.org/10.21314/JCF.2016.322)).
4. **Deflated Sharpe Ratio** mit der Anzahl der Rasterversuche und der Varianz der Versuchs-Sharpes
   ([Bailey, López de Prado 2014](https://doi.org/10.3905/jpm.2014.40.5.094)).
5. **Diagnose** der besten Konfiguration auf den Entwicklungsdaten: alle Kennzahlen, Stresstests,
   10 000 Monte-Carlo-Ziehungen der Trades, 10 000 stationäre Block-Bootstraps der Tagesrenditen
   ([Politis, Romano 1994](https://doi.org/10.1080/01621459.1994.10476870)), Krisenperioden, Entfernen der
   besten 1 % / 5 % Trades, zufälliges Auslassen von 10 % / 25 % der Trades.
6. **Holdout**: einmalige Auswertung der gewählten Konfiguration auf den letzten 20 %, zusätzlich mit
   doppelten Kosten.

### Entscheidungskriterien

| Prüfung | Schwelle |
|---|---|
| Walk-Forward-OOS-Sharpe | > 0 |
| Walk-Forward PSR (P[SR > 0]) | ≥ 0,95 |
| Deflated Sharpe Ratio | ≥ 0,95 |
| PBO | < 0,5 |
| Sharpe bei doppelten Kosten | > 0 |
| Holdout-Rendite | > 0 |
| Holdout PSR | ≥ 0,90 |

- **ACCEPT**: alle Prüfungen erfüllt.
- **CANDIDATE**: alle Entwicklungsprüfungen erfüllt, der Holdout bestätigt aber nicht ausreichend.
- **REJECT**: mindestens eine Entwicklungsprüfung verfehlt.

Im validierten Paper-Trading-Modus handelt die Engine ACCEPT- und CANDIDATE-Konfigurationen der ereignisbasierten Studien; CANDIDATE gilt dort als Forward-Test. Die Tagesstudien (TSMOM, Overnight Drift, Pairs) sind noch nicht an die Paper-Engine angebunden (siehe ROADMAP).

### Kennzahlen

`quant_engine/backtest/metrics.py`: Gesamtrendite, CAGR, Volatilität, Sharpe, Sortino, Calmar, maximaler
Drawdown und Dauer, Recovery-Faktor, VaR/ES 95 % und 99 %, Schiefe, Kurtosis, PSR, Newey-West-t-Statistik,
R² der Equity-Kurve, K-Ratio, Anzahl Trades, Trefferquote, durchschnittlicher Gewinn/Verlust, Payoff-Ratio
(RR), Profit-Faktor, Erwartungswert je Trade, längste Verlust- und Gewinnserie, Haltedauer, Kostenanteil,
Anteil des PnL aus den besten 5 % Trades, MFE/MAE. Risk of Ruin aus der Trade-Monte-Carlo (Anteil der Pfade
mit Drawdown ≥ 50 %).

## 5. Bedingter Wahrscheinlichkeits-Scanner

`quant_engine/research/scanner.py` und `features.py`:

- **Bedingungen**: Stunde, Wochentag, Monat, Session (Asien/London/NY/Überlappung), Momentum 30/60 min,
  Geschwindigkeit (5 min), Beschleunigung, Trendstärke (Efficiency Ratio), Volatilitäts-Perzentil,
  Range/ATR (Kompression/Expansion), Cross-Asset-Momentum, Eröffnungslücke, Volumen-Perzentil (Krypto),
  Schock-Bars als datengetriebener Nachrichten-Proxy: |Rendite| > 6 × robuste Skala, wobei die Skala
  1,4826 × Median der |Rendite| derselben Tagesminute über die vorigen 40 Sessions ist (nur Vergangenheit). Kontinuierliche
  Merkmale werden in Terzile geteilt, mit Schwellen nur aus der Entdeckungsstichprobe. Einzelne Bedingungen
  und Paare.
- **Horizonte**: 1, 5, 15, 30, 60, 120 Minuten, nur innerhalb derselben Session.
- **Statistik je Bedingung**: P(R>0|C), P(R<0|C), E[R|C], Std, EV nach Round-Trip-Kosten, gepoolter Mittelwert
  mit nach Handelstagen geclustertem Standardfehler (überlappende Signale am selben Tag sind nicht
  unabhängig), 95 %-Konfidenzintervall, Bayes-Posterior P(μ > 0) mit skeptischem Prior.
- **Schutz vor Data Snooping**: Entdeckung/Validierung 60/40 nach Zeit innerhalb der Entwicklungsdaten,
  Benjamini-Hochberg-FDR über alle Tests ([Benjamini, Hochberg 1995](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x)),
  Validierung verlangt gleiches Vorzeichen, p < 0,05 und positiven EV nach Kosten in beiden Teilen.
- Validierte Bedingungen gehen in die **Hypothesen-Engine** (`hypotheses.py`): Umwandlung in Regeln,
  realistischer Backtest, Deflation über *alle* gescannten Tests, eine Holdout-Auswertung pro Instrument.

## 6. Intraday-Saisonalität

`quant_engine/research/seasonality.py` (nur Entwicklungsdaten): pro lokaler Minute Mittelwert, Median, Std,
P(auf)/P(ab), Fortsetzung vs. Umkehr, Volatilitätsverteilung, MFE/MAE über 30 Minuten. Ereignisfenster
(−30 bis +120 Minuten) um feste Uhrzeiten: London Open 08:00 London, Xetra-Eröffnung 09:00 Berlin,
NY Open 09:30 NY, NY Close 16:00 NY, Gold-Fix 10:30 und 15:00 London, WM/R-FX-Fix 16:00 London sowie die
typischen US-Veröffentlichungszeiten 08:30, 10:00 und 14:00 NY.

**Einschränkung:** Das Repository enthält keinen Wirtschaftskalender (erfundene FOMC- oder CPI-Termine
würden die Forschung verfälschen). Die Makro-Fenster werden deshalb an **jedem** Handelstag zur jeweiligen
Uhrzeit gemessen, nicht nur an Veröffentlichungstagen. Ein echter Kalender kann als CSV in `data/events/`
(`ts_utc,event,importance`) abgelegt werden und wird von `data/events.load_calendar()` gelesen.

## 7. Zeitreihen- und Wahrscheinlichkeitsmodelle

`quant_engine/analytics/` — jeweils nur dort eingesetzt, wo das Modell zur Frage passt:

| Methode | Einsatz | Code |
|---|---|---|
| Bedingte Wahrscheinlichkeit, Bayes (Beta-Binomial, Normal-Posterior, Bayes-Faktor) | Scanner, Trefferquoten | `bayes.py`, `scanner.py` |
| Hypothesentests (t, Binomial, Wilson-KI, Welch, HAC/Newey-West, BH/Holm) | alle Signifikanzaussagen | `stats.py` |
| ADF/KPSS, Ljung-Box, Varianzquotient (Lo-MacKinlay), Hurst | Random-Walk-Prüfung | `timeseries.py` |
| Regression mit HAC-Fehlern | Faktor- und Drift-Tests | `timeseries.ols_hac` |
| GARCH(1,1), GJR-GARCH, EGARCH (Student-t), Vergleich per AIC | Volatilitätsprognose, Vol-Scaling | `timeseries.fit_garch` |
| Ornstein-Uhlenbeck (AR(1)-Schätzung, Halbwertszeit) | Spreads in Pairs/Mean Reversion | `timeseries.fit_ou` |
| Kalman-Filter (Local Level, dynamisches Hedge-Ratio) | Trendfilter, Pairs | `timeseries.kalman_*` |
| Periodogramm (Fourier) | Zyklen in Tagesrenditen | `timeseries.periodogram_cycles` |
| Extremwerttheorie (Peaks over Threshold, GPD) | Tail-Risiko, ES | `timeseries.evt_pot` |
| Mutual Information | nichtlineare Abhängigkeit Merkmal → Rendite | `timeseries.mutual_information` |
| Change-Point (PELT, CUSUM) | Strukturbrüche | `timeseries.change_points`, `cusum_online` |
| Markov-Kette (Renditeterzile), Gauss-HMM (3 Zustände, gefilterte Wahrscheinlichkeiten, BIC ausgewiesen) | Regime | `regimes.py` |
| Monte Carlo, Bootstrap | Robustheit | `backtest/robustness.py` |

## 8. Machine Learning

`quant_engine/ml/models.py`:

- Ziel: Vorzeichen (Wahrscheinlichkeit) und Größe der Rendite über 60 Minuten, aus kausalen Merkmalen.
- Modelle: Basisrate, Momentum-Logit mit einem Merkmal, logistische Regression, Random Forest, XGBoost,
  LightGBM, LSTM (klein). Unsicherheit: LightGBM-Quantilregression 10 %/90 % als Prognoseintervall.
- Expandierendes Walk-Forward mit Purging und Embargo (López de Prado, *Advances in Financial Machine
  Learning*, Wiley 2018).
- Ein Modell zählt nur als Mehrwert, wenn es die Basisrate beim Log-Loss mit einem
  Diebold-Mariano-p < 0,05 schlägt **und** die kostenbereinigte Handelsregel OOS positiv ist.
- Ein Temporal Fusion Transformer wurde bewusst nicht gebaut: Er hätte nur Sinn, wenn einfachere Modelle
  bereits OOS-Mehrwert zeigen. Das ist nicht der Fall (siehe RESEARCH_LOG).

## 9. Regime

`quant_engine/research/regime_study.py`: Tagesrenditen jeder Studie (Entwicklungsdaten) werden mit
**verzögerten** Regime-Labels verbunden: Trend (auf/ab/seitwärts), Volatilität (niedrig/normal/hoch),
Schocktage (Nachrichten-/Liquiditätsschock-Proxy), gefilterter HMM-Zustand. Ausgabe: Mittelwert, Sharpe,
Trefferquote und Welch-Test gegen die übrigen Tage, BH-korrigiert über alle Zellen.

## 10. Paper Trading

`quant_engine/paper/`: ausschließlich simuliert. Lokaler Broker-Simulator mit demselben Kostenmodell,
Risikomanager (Tagesverlustgrenze, Drawdown-Kill, Bruttohebel-Grenze), persistenter Kill Switch
(`results/paper/KILL_SWITCH`), Journal und Equity-Log. Ein Alpaca-Paper-Adapter existiert, sendet aber nur an
den Paper-Endpunkt und ist in dieser Umgebung nicht erreichbar. Es gibt keinen Code-Pfad für Echtgeld-Orders.
