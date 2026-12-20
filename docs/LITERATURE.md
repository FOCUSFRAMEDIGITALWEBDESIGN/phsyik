# Literatur

55 Quellen. 47 mit unabhängig bestätigter DOI bzw. URL, 8 mit bestätigten bibliografischen Daten, bei denen die DOI-Zeichenkette selbst in der Recherche nicht angezeigt wurde (als 'teilweise' markiert). Ergebnisse sind auf Abstract-Niveau wiedergegeben; 'Schwächen' ist eine eigene methodische Einschätzung. Eine bei der Prüfung entdeckte fehlerhafte DOI (Evans 2018) wurde korrigiert.

Legende: ✓ = DOI/URL unabhängig bestätigt · ◐ = bibliografische Daten bestätigt, DOI nicht direkt angezeigt.

## Intraday-Momentum / Noise Band

### ◐ Zarattini, C.; Aziz, A.; Barbon, A. (2024): *Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)*

- **Quelle:** Swiss Finance Institute Research Paper No. 24-97 (working paper) · [Link](https://www.sfi.ch/de/publications/n-24-97-beat-the-market-an-effective-intraday-momentum-strategy-for-s-p500-etf-spy)
- **Mathematische Grundlage:** Noise-Band um max/min(Open, Vortagesschluss) mit σ = Mittel der |Close_t/Open − 1| der letzten 14 Tage zur gleichen Uhrzeit; Volatilitäts-Targeting; VWAP-Trailing-Stop.
- **Ergebnisse (laut Abstract/Quelle):** Laut Paper/Zusammenfassungen 2007–2024 (SPY): 19,6 % p.a. netto, Sharpe 1,33; Drittquelle nennt ca. −25 % Max-Drawdown.
- **Schwächen (eigene Einschätzung):** Working Paper ohne Peer Review; Kosten-/Slippage-Annahmen nicht unabhängig geprüft; In-Sample-Parameterwahl; ETF statt Index-CFD.
- **Verwendung im Projekt:** strategies/noise_band.py (Re-Implementierung, eigene Validierung)

## Opening Range Breakout

### ◐ Zarattini, C.; Aziz, A. (2023): *Can Day Trading Really Be Profitable?*

- **Quelle:** SSRN Working Paper 4416622; SFI Research Paper 24-98 · [Link](https://papers.ssrn.com/abstract=4416622)
- **Mathematische Grundlage:** 5-Minuten-Opening-Range, Ausbruch in Richtung der ersten Kerze, Stop am anderen Range-Ende, Risiko-basierte Positionsgröße.
- **Ergebnisse (laut Abstract/Quelle):** Laut Abstract 2016–2023 auf QQQ/TQQQ deutlich über Buy-and-Hold.
- **Schwächen (eigene Einschätzung):** Hebel-ETF (TQQQ); Drittkritik: kein Spread/Slippage-Modell, kein Out-of-Sample-Zeitraum.
- **Verwendung im Projekt:** strategies/library.py: OpeningRangeBreakout

## Intraday-Momentum

### ✓ Gao, L.; Han, Y.; Li, S. Z.; Zhou, G. (2018): *Market intraday momentum*

- **Quelle:** Journal of Financial Economics 129(2), 394–414 · [10.1016/j.jfineco.2018.05.009](https://doi.org/10.1016/j.jfineco.2018.05.009)
- **Mathematische Grundlage:** Prädiktive Regression r_{letzte 30 min} = α + β·r_{erste 30 min} + ε.
- **Ergebnisse (laut Abstract/Quelle):** SPY 1993–2013: Rendite der ersten halben Stunde sagt die der letzten halben Stunde voraus; auch bei weiteren ETFs.
- **Schwächen (eigene Einschätzung):** Effekt in jüngeren Daten schwächer berichtet; sehr geringe Zahl Signale pro Tag; Kosten im letzten Halbstundenfenster relevant.
- **Verwendung im Projekt:** Hypothese im Scanner (Tageszeit × Momentum), Motivation Noise Band

## Intraday-Momentum (Mechanismus)

### ✓ Baltussen, G.; Da, Z.; Lammers, S.; Martens, M. (2021): *Hedging demand and market intraday momentum*

- **Quelle:** Journal of Financial Economics 142(1), 377–403 · [10.1016/j.jfineco.2021.04.029](https://doi.org/10.1016/j.jfineco.2021.04.029)
- **Mathematische Grundlage:** Gamma-Hedging von Options-Market-Makern/gehebelten ETFs erzeugt Trading in Richtung der Preisbewegung.
- **Ergebnisse (laut Abstract/Quelle):** Intraday-Momentum in >60 Futures (1974–2020), ökonomisch und statistisch signifikant, Umkehr in den Folgetagen.
- **Schwächen (eigene Einschätzung):** Gamma-Positionierung nur geschätzt; für unsere CFD-Daten ohne Optionsdaten nicht direkt testbar.
- **Verwendung im Projekt:** Interpretation der Noise-Band-Ergebnisse

## Time-Series-Momentum

### ✓ Moskowitz, T. J.; Ooi, Y. H.; Pedersen, L. H. (2012): *Time series momentum*

- **Quelle:** Journal of Financial Economics 104(2), 228–250 · [10.1016/j.jfineco.2011.11.003](https://doi.org/10.1016/j.jfineco.2011.11.003)
- **Mathematische Grundlage:** Signal sign(r_{t−12m,t}), Position skaliert mit 40 %/σ_t (EWMA-Volatilität).
- **Ergebnisse (laut Abstract/Quelle):** Signifikantes TSMOM in 58 Futures; diversifiziertes Portfolio mit abnormalen Renditen und geringer Faktor-Exposure.
- **Schwächen (eigene Einschätzung):** Futures-Universum, Kosten approximiert; spätere Perioden schwächer; Volatilitäts-Skalierung erhöht Turnover.
- **Verwendung im Projekt:** strategies/daily.py: tsmom

## Trendfolge

### ◐ Hurst, B.; Ooi, Y. H.; Pedersen, L. H. (2017): *A Century of Evidence on Trend-Following Investing*

- **Quelle:** Journal of Portfolio Management 44(1) (Fall 2017) · [10.3905/jpm.2017.44.1.015](https://doi.org/10.3905/jpm.2017.44.1.015)
- **Mathematische Grundlage:** 1-, 3-, 12-Monats-TSMOM, gleichgewichtet über 67 Märkte, volatilitätsskaliert.
- **Ergebnisse (laut Abstract/Quelle):** Laut AQR-Zusammenfassung positive Durchschnittsrenditen in jeder Dekade seit 1880.
- **Schwächen (eigene Einschätzung):** Frühe Daten rekonstruiert; Kostenannahmen für historische Perioden unsicher.
- **Verwendung im Projekt:** strategies/daily.py: tsmom (Kontext)

## Overnight-Drift

### ✓ Lou, D.; Polk, C.; Skouras, S. (2019): *A tug of war: Overnight versus intraday expected returns*

- **Quelle:** Journal of Financial Economics 134(1), 192–213 · [10.1016/j.jfineco.2019.03.011](https://doi.org/10.1016/j.jfineco.2019.03.011)
- **Mathematische Grundlage:** Zerlegung r = r_overnight + r_intraday; Portfolio-Sortierungen.
- **Ergebnisse (laut Abstract/Quelle):** Persistente Overnight- und Intraday-Fortsetzung mit gegenläufiger Umkehr; Strategiegewinne fallen entweder overnight oder intraday an.
- **Schwächen (eigene Einschätzung):** Querschnitt von Einzelaktien; für Index-ETFs nur indirekt übertragbar.
- **Verwendung im Projekt:** strategies/daily.py: overnight_drift

## Intraday-Saisonalität

### ✓ Heston, S. L.; Korajczyk, R. A.; Sadka, R. (2010): *Intraday Patterns in the Cross-Section of Stock Returns*

- **Quelle:** Journal of Finance 65(4), 1369–1407 · [10.1111/j.1540-6261.2010.01573.x](https://doi.org/10.1111/j.1540-6261.2010.01573.x)
- **Mathematische Grundlage:** Autokorrelation von Halbstundenrenditen bei Lags, die Vielfache eines Handelstags sind.
- **Ergebnisse (laut Abstract/Quelle):** Signifikante Fortsetzung zu gleichen Tageszeiten bis zu 40 Handelstage.
- **Schwächen (eigene Einschätzung):** Effektgrößen klein im Verhältnis zu Kosten; Einzelaktien.
- **Verwendung im Projekt:** research/seasonality.py, Scanner-Merkmal hour

## Pairs Trading

### ✓ Gatev, E.; Goetzmann, W. N.; Rouwenhorst, K. G. (2006): *Pairs Trading: Performance of a Relative-Value Arbitrage Rule*

- **Quelle:** Review of Financial Studies 19(3), 797–827 · [10.1093/rfs/hhj020](https://doi.org/10.1093/rfs/hhj020)
- **Mathematische Grundlage:** Distanzmethode: minimale Summe quadrierter Abweichungen normierter Preise; Einstieg bei 2σ Spread.
- **Ergebnisse (laut Abstract/Quelle):** 1962–2002 bis zu 11 % p.a. Überrendite selbstfinanzierender Paarportfolios.
- **Schwächen (eigene Einschätzung):** Rückgang der Profitabilität in späteren Jahren berichtet; Leerverkaufskosten.
- **Verwendung im Projekt:** strategies/daily.py: pairs_trading

## Technische Regeln / Bootstrap

### ✓ Brock, W.; Lakonishok, J.; LeBaron, B. (1992): *Simple Technical Trading Rules and the Stochastic Properties of Stock Returns*

- **Quelle:** Journal of Finance 47(5), 1731–1764 · [10.1111/j.1540-6261.1992.tb04681.x](https://doi.org/10.1111/j.1540-6261.1992.tb04681.x)
- **Mathematische Grundlage:** Moving-Average- und Trading-Range-Break-Regeln; Bootstrap unter Nullmodellen (Random Walk, AR(1), GARCH-M, EGARCH).
- **Ergebnisse (laut Abstract/Quelle):** Kaufsignale mit höheren Renditen als Verkaufssignale (DJIA 1897–1986).
- **Schwächen (eigene Einschätzung):** Keine Transaktionskosten; Data-Snooping-Kritik (Sullivan/Timmermann/White).
- **Verwendung im Projekt:** Bootstrap-Nullmodell-Logik in backtest/robustness.py

## Gold-Fixing

### ◐ Caminschi, A.; Heaney, R. (2014): *Fixing a Leaky Fixing: Short-Term Market Reactions to the London PM Gold Price Fixing*

- **Quelle:** Journal of Futures Markets 34(11), 1003–1039 · [10.1002/fut.21670](https://doi.org/10.1002/fut.21670)
- **Mathematische Grundlage:** Ereignisstudie um den Fixing-Beginn (Volumen, Volatilität, Renditen GC-Future/GLD).
- **Ergebnisse (laut Abstract/Quelle):** Erhöhte Volatilität/Volumen direkt nach Fixing-Beginn, Informationsabfluss vor Veröffentlichung.
- **Schwächen (eigene Einschätzung):** Fixing-Verfahren 2015 reformiert (LBMA Gold Price) – Übertragbarkeit auf spätere Jahre offen.
- **Verwendung im Projekt:** strategies/library.py: FixReversal; Seasonality-Anker gold_pm_fix

## FX-Fixing

### ✓ Evans, M. D. D. (2018): *Forex trading and the WMR Fix*

- **Quelle:** Journal of Banking & Finance 87, 233–247 · [10.1016/j.jbankfin.2017.09.017](https://doi.org/10.1016/j.jbankfin.2017.09.017)
- **Mathematische Grundlage:** Mikrostruktur-Modell kompetitiven Handels um das 16:00-London-Fix.
- **Ergebnisse (laut Abstract/Quelle):** Außergewöhnliche Volatilität und negative serielle Korrelation der Preisänderungen um das Fix (21 Währungen).
- **Schwächen (eigene Einschätzung):** Zeitraum vor der Fix-Reform (Fenster 2015 auf 5 Minuten verlängert).
- **Verwendung im Projekt:** FixReversal (EURUSD/GBPUSD), Anker wmr_fx_fix

## News / Makro-Ankündigungen

### ✓ Andersen, T. G.; Bollerslev, T.; Diebold, F. X.; Vega, C. (2003): *Micro Effects of Macro Announcements: Real-Time Price Discovery in Foreign Exchange*

- **Quelle:** American Economic Review 93(1), 38–62 · [10.1257/000282803321455151](https://doi.org/10.1257/000282803321455151)
- **Mathematische Grundlage:** Reaktion von 5-min-Renditen auf standardisierte Überraschungen (Ist − Erwartung).
- **Ergebnisse (laut Abstract/Quelle):** Überraschungen bewegen Kurse sprunghaft; schlechte Nachrichten wirken stärker.
- **Schwächen (eigene Einschätzung):** Erfordert Konsenserwartungen (nicht frei verfügbar) – bei uns nur Schock-Proxy ohne Erwartungsdaten.
- **Verwendung im Projekt:** data/events.py (shock_bars), PostNewsMomentum

## Intraday-Volatilitätsmuster

### ✓ Andersen, T. G.; Bollerslev, T. (1997): *Intraday periodicity and volatility persistence in financial markets*

- **Quelle:** Journal of Empirical Finance 4(2–3), 115–158 · [10.1016/S0927-5398(97)00004-2](https://doi.org/10.1016/S0927-5398(97)00004-2)
- **Mathematische Grundlage:** Flexible-Fourier-Form für die periodische Komponente der Intraday-Volatilität.
- **Ergebnisse (laut Abstract/Quelle):** Starke Intraday-Periodizität verzerrt Persistenzschätzungen von Hochfrequenzrenditen.
- **Schwächen (eigene Einschätzung):** Fokus auf Volatilität, nicht auf Richtung.
- **Verwendung im Projekt:** Session-abhängige Spreads, Minuten-Volatilitätsprofil, Fourier-Analyse

## Backtest-Overfitting

### ✓ Bailey, D. H.; López de Prado, M. (2014): *The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality*

- **Quelle:** Journal of Portfolio Management 40(5), 94–107 · [10.3905/jpm.2014.40.5.094](https://doi.org/10.3905/jpm.2014.40.5.094)
- **Mathematische Grundlage:** DSR = Φ(((SR − SR₀)√(T−1)) / √(1 − γ₃SR + (γ₄−1)/4·SR²)), SR₀ = erwartetes Maximum von N Versuchen.
- **Ergebnisse (laut Abstract/Quelle):** Korrigiert Sharpe für Mehrfachtests und Nicht-Normalität.
- **Schwächen (eigene Einschätzung):** Anzahl effektiv unabhängiger Versuche schwer bestimmbar; wir verwenden konservativ die Gittergröße bzw. alle Scanner-Tests.
- **Verwendung im Projekt:** backtest/validation.py: deflated_sharpe

### ✓ Bailey, D. H.; Borwein, J. M.; López de Prado, M.; Zhu, Q. J. (2017): *The Probability of Backtest Overfitting*

- **Quelle:** Journal of Computational Finance 20(4) · [10.21314/JCF.2016.322](https://doi.org/10.21314/JCF.2016.322)
- **Mathematische Grundlage:** Combinatorially Symmetric Cross-Validation (CSCV): Rang der IS-besten Konfiguration im OOS, Logit-Verteilung.
- **Ergebnisse (laut Abstract/Quelle):** Schätzt die Wahrscheinlichkeit, dass die IS-beste Strategie OOS unter dem Median liegt.
- **Schwächen (eigene Einschätzung):** Setzt Stationarität über die Blöcke voraus; sagt nichts über absolute Profitabilität.
- **Verwendung im Projekt:** backtest/validation.py: pbo_cscv (S=16)

## Mehrfachtests

### ✓ Harvey, C. R.; Liu, Y.; Zhu, H. (2016): *… and the Cross-Section of Expected Returns*

- **Quelle:** Review of Financial Studies 29(1), 5–68 · [10.1093/rfs/hhv059](https://doi.org/10.1093/rfs/hhv059)
- **Mathematische Grundlage:** Bonferroni/Holm/BHY-Schwellen für Faktortests; zeitliche Entwicklung der Testanzahl.
- **Ergebnisse (laut Abstract/Quelle):** Neue Faktoren sollten t > 3 erreichen; viele publizierte Befunde vermutlich falsch-positiv.
- **Schwächen (eigene Einschätzung):** Annahmen über die Zahl nicht publizierter Tests.
- **Verwendung im Projekt:** Scanner: BH/Holm/BY-Korrektur, strenge Akzeptanzkriterien

### ✓ Benjamini, Y.; Hochberg, Y. (1995): *Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing*

- **Quelle:** Journal of the Royal Statistical Society B 57(1), 289–300 · [10.1111/j.2517-6161.1995.tb02031.x](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x)
- **Mathematische Grundlage:** Sortierte p-Werte p_(i) ≤ i·q/m → Ablehnung; kontrolliert E[V/R].
- **Ergebnisse (laut Abstract/Quelle):** FDR-Kontrolle mit deutlich mehr Power als FWER-Verfahren.
- **Schwächen (eigene Einschätzung):** Beweis für unabhängige/positiv abhängige Tests; bei beliebiger Abhängigkeit BY-Variante nötig.
- **Verwendung im Projekt:** analytics/stats.py: adjust_pvalues; Scanner, Saisonalität, Regime

## Backtest-Haircut

### ◐ Harvey, C. R.; Liu, Y. (2015): *Backtesting*

- **Quelle:** Journal of Portfolio Management 42(1) (Fall 2015) · [10.3905/jpm.2015.42.1.013](https://doi.org/10.3905/jpm.2015.42.1.013)
- **Mathematische Grundlage:** Haircut der Sharpe Ratio über mehrfachtest-adjustierte p-Werte.
- **Ergebnisse (laut Abstract/Quelle):** Pauschaler 50 %-Abschlag auf Backtest-Sharpe ist oft unangemessen; Haircut hängt von Testanzahl ab.
- **Schwächen (eigene Einschätzung):** Benötigt Annahme über Korrelation der Versuche.
- **Verwendung im Projekt:** Interpretation Dev- vs. OOS-Sharpe

## Data Snooping

### ✓ White, H. (2000): *A Reality Check for Data Snooping*

- **Quelle:** Econometrica 68(5), 1097–1126 · [10.1111/1468-0262.00152](https://doi.org/10.1111/1468-0262.00152)
- **Mathematische Grundlage:** Bootstrap-Verteilung des Maximums der Performance-Differenzen ggü. Benchmark.
- **Ergebnisse (laut Abstract/Quelle):** Test, ob das beste Modell einer Spezifikationssuche den Benchmark wirklich schlägt.
- **Schwächen (eigene Einschätzung):** Konservativ bei vielen schlechten Alternativen (→ Hansen 2005).
- **Verwendung im Projekt:** Validierungslogik (DSR/PBO als Alternativen), Roadmap: SPA-Test

### ✓ Hansen, P. R. (2005): *A Test for Superior Predictive Ability*

- **Quelle:** Journal of Business & Economic Statistics 23(4), 365–380 · [10.1198/073500105000000063](https://doi.org/10.1198/073500105000000063)
- **Mathematische Grundlage:** Studentisierter Reality-Check mit Rekentrierung irrelevanter Alternativen.
- **Ergebnisse (laut Abstract/Quelle):** Mächtiger und weniger empfindlich gegenüber irrelevanten Alternativen als White (2000).
- **Schwächen (eigene Einschätzung):** Bootstrap-Blocklänge beeinflusst Ergebnis.
- **Verwendung im Projekt:** Roadmap (geplante Ergänzung)

## Bootstrap

### ✓ Politis, D. N.; Romano, J. P. (1994): *The Stationary Bootstrap*

- **Quelle:** Journal of the American Statistical Association 89(428), 1303–1313 · [10.1080/01621459.1994.10476870](https://doi.org/10.1080/01621459.1994.10476870)
- **Mathematische Grundlage:** Blöcke mit geometrisch verteilter Länge (Mittel 1/p) → stationäre Pseudo-Reihe.
- **Ergebnisse (laut Abstract/Quelle):** Konsistente Inferenz für schwach abhängige stationäre Daten.
- **Schwächen (eigene Einschätzung):** Wahl der mittleren Blocklänge.
- **Verwendung im Projekt:** analytics/stats.py: stationary_bootstrap_indices; 10.000 Block-Bootstrap-Simulationen

## Performance-Statistik

### ✓ Lo, A. W. (2002): *The Statistics of Sharpe Ratios*

- **Quelle:** Financial Analysts Journal 58(4), 36–52 · [10.2469/faj.v58.n4.2453](https://doi.org/10.2469/faj.v58.n4.2453)
- **Mathematische Grundlage:** Asymptotische Verteilung der Sharpe Ratio inkl. serieller Korrelation; korrekte Annualisierung.
- **Ergebnisse (laut Abstract/Quelle):** Serielle Korrelation kann die annualisierte Sharpe deutlich überschätzen; √12-Regel nur unter Spezialbedingungen.
- **Schwächen (eigene Einschätzung):** Asymptotisch; kleine Stichproben.
- **Verwendung im Projekt:** backtest/metrics.py: probabilistic_sharpe (mit Higher-Moments-Korrektur)

## HAC-Inferenz

### ✓ Newey, W. K.; West, K. D. (1987): *A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix*

- **Quelle:** Econometrica 55(3), 703–708 · [10.2307/1913610](https://doi.org/10.2307/1913610)
- **Mathematische Grundlage:** Bartlett-Kernel-gewichtete Autokovarianzen → positiv semidefinite Kovarianzmatrix.
- **Ergebnisse (laut Abstract/Quelle):** Konsistent unter allgemeinen Bedingungen.
- **Schwächen (eigene Einschätzung):** Bandbreitenwahl; Größenverzerrung in kleinen Stichproben.
- **Verwendung im Projekt:** metrics.newey_west_tstat, analytics.stats.hac_tstat, timeseries.ols_hac

## Prognosevergleich

### ◐ Diebold, F. X.; Mariano, R. S. (1995): *Comparing Predictive Accuracy*

- **Quelle:** Journal of Business & Economic Statistics 13(3), 253–263 · [10.1080/07350015.1995.10524599](https://doi.org/10.1080/07350015.1995.10524599)
- **Mathematische Grundlage:** d_t = L(e₁,t) − L(e₂,t); DM = d̄ / √(2π f̂_d(0)/T) ~ N(0,1).
- **Ergebnisse (laut Abstract/Quelle):** Test auf gleiche Prognosegüte für beliebige Verlustfunktionen.
- **Schwächen (eigene Einschätzung):** Laut Diebold (2015) für Prognosen, nicht Modelle gedacht; Größenverzerrung in kleinen Stichproben.
- **Verwendung im Projekt:** ml/models.py: diebold_mariano (ML vs. Basisrate)

## Random-Walk-Tests

### ◐ Lo, A. W.; MacKinlay, A. C. (1988): *Stock Market Prices Do Not Follow Random Walks: Evidence from a Simple Specification Test*

- **Quelle:** Review of Financial Studies 1(1), 41–66 · [10.1093/rfs/1.1.41](https://doi.org/10.1093/rfs/1.1.41)
- **Mathematische Grundlage:** VR(q) = Var(r_t(q)) / (q·Var(r_t)); heteroskedastie-robuste z-Statistik.
- **Ergebnisse (laut Abstract/Quelle):** Random Walk für wöchentliche US-Renditen 1962–1985 abgelehnt (v. a. kleine Aktien).
- **Schwächen (eigene Einschätzung):** Ablehnung impliziert keine ausbeutbare Ineffizienz; Ergebnis periodenabhängig.
- **Verwendung im Projekt:** analytics/timeseries.py: variance_ratio

## Volatilitätsmodelle

### ✓ Engle, R. F. (1982): *Autoregressive Conditional Heteroscedasticity with Estimates of the Variance of United Kingdom Inflation*

- **Quelle:** Econometrica 50(4), 987–1007 (JSTOR 1912773) · [10.2307/1912773](https://doi.org/10.2307/1912773)
- **Mathematische Grundlage:** σ²_t = ω + Σ α_i ε²_{t−i}; LM-Test über Autokorrelation quadrierter Residuen.
- **Ergebnisse (laut Abstract/Quelle):** Signifikanter ARCH-Effekt in UK-Inflation 1958–77.
- **Schwächen (eigene Einschätzung):** Viele Lags nötig (→ GARCH).
- **Verwendung im Projekt:** Ljung-Box auf quadrierten Renditen, GARCH-Familie

### ✓ Bollerslev, T. (1986): *Generalized autoregressive conditional heteroskedasticity*

- **Quelle:** Journal of Econometrics 31(3), 307–327 · [10.1016/0304-4076(86)90063-1](https://doi.org/10.1016/0304-4076(86)90063-1)
- **Mathematische Grundlage:** σ²_t = ω + α ε²_{t−1} + β σ²_{t−1}.
- **Ergebnisse (laut Abstract/Quelle):** Bessere Anpassung als ARCH.
- **Schwächen (eigene Einschätzung):** Symmetrisch (kein Leverage-Effekt).
- **Verwendung im Projekt:** analytics/timeseries.py: fit_garch (GARCH)

### ✓ Nelson, D. B. (1991): *Conditional Heteroskedasticity in Asset Returns: A New Approach*

- **Quelle:** Econometrica 59(2), 347–370 · [10.2307/2938260](https://doi.org/10.2307/2938260)
- **Mathematische Grundlage:** log σ²_t = ω + β log σ²_{t−1} + α(|z| − E|z|) + γ z (EGARCH).
- **Ergebnisse (laut Abstract/Quelle):** Erlaubt asymmetrische Reaktion der Volatilität auf Renditeschocks.
- **Schwächen (eigene Einschätzung):** Mehrstufige Prognosen nicht geschlossen.
- **Verwendung im Projekt:** fit_garch (EGARCH)

### ◐ Glosten, L. R.; Jagannathan, R.; Runkle, D. E. (1993): *On the Relation between the Expected Value and the Volatility of the Nominal Excess Return on Stocks*

- **Quelle:** Journal of Finance 48(5), 1779–1801 · [10.1111/j.1540-6261.1993.tb05128.x](https://doi.org/10.1111/j.1540-6261.1993.tb05128.x)
- **Mathematische Grundlage:** σ²_t = ω + (α + γ·1{ε<0}) ε²_{t−1} + β σ²_{t−1} (GJR-GARCH).
- **Ergebnisse (laut Abstract/Quelle):** Asymmetrie der bedingten Varianz.
- **Schwächen (eigene Einschätzung):** Parameterstabilität über Regime.
- **Verwendung im Projekt:** fit_garch (GJR)

## Realisierte Volatilität

### ✓ Andersen, T. G.; Bollerslev, T. (1998): *Answering the Skeptics: Yes, Standard Volatility Models Do Provide Accurate Forecasts*

- **Quelle:** International Economic Review 39(4), 885–905 · [10.2307/2527343](https://doi.org/10.2307/2527343)
- **Mathematische Grundlage:** Realisierte Varianz aus Intraday-Renditen als Proxy der latenten Volatilität.
- **Ergebnisse (laut Abstract/Quelle):** GARCH-Prognosen sind genau, wenn mit realisierter statt quadrierter Tagesrendite evaluiert wird.
- **Schwächen (eigene Einschätzung):** Mikrostrukturrauschen bei sehr hoher Frequenz.
- **Verwendung im Projekt:** features/indicators.py: realized_vol; Vol.-Targeting

## Regime-Switching

### ✓ Hamilton, J. D. (1989): *A New Approach to the Economic Analysis of Nonstationary Time Series and the Business Cycle*

- **Quelle:** Econometrica 57(2), 357–384 · [10.2307/1912559](https://doi.org/10.2307/1912559)
- **Mathematische Grundlage:** AR-Parameter folgen einer latenten Markov-Kette; ML-Schätzung mit Filter.
- **Ergebnisse (laut Abstract/Quelle):** Wechsel zwischen Wachstums- und Rezessionsregime im US-BIP.
- **Schwächen (eigene Einschätzung):** Regime ex post gut, ex ante schwer identifizierbar.
- **Verwendung im Projekt:** analytics/regimes.py: HMM-Regime (kausal gefiltert)

## HMM

### ✓ Rabiner, L. R. (1989): *A Tutorial on Hidden Markov Models and Selected Applications in Speech Recognition*

- **Quelle:** Proceedings of the IEEE 77(2), 257–286 · [10.1109/5.18626](https://doi.org/10.1109/5.18626)
- **Mathematische Grundlage:** Forward-Backward, Viterbi, Baum-Welch (EM).
- **Ergebnisse (laut Abstract/Quelle):** Standardreferenz zu HMM-Algorithmen.
- **Schwächen (eigene Einschätzung):** Lokale Optima des EM (→ mehrere Neustarts).
- **Verwendung im Projekt:** analytics/regimes.py: fit_hmm (Forward-Filter statt Smoother, um Look-ahead zu vermeiden)

## Kalman-Filter

### ✓ Kalman, R. E. (1960): *A New Approach to Linear Filtering and Prediction Problems*

- **Quelle:** Journal of Basic Engineering 82(1), 35–45 · [10.1115/1.3662552](https://doi.org/10.1115/1.3662552)
- **Mathematische Grundlage:** Rekursive lineare Zustandsschätzung (Prädiktion/Korrektur) bei Gauß-Rauschen.
- **Ergebnisse (laut Abstract/Quelle):** Optimaler linearer Filter.
- **Schwächen (eigene Einschätzung):** Linear-Gauß-Annahmen; Wahl der Rauschvarianzen.
- **Verwendung im Projekt:** analytics/timeseries.py: kalman_local_level, kalman_hedge_ratio (Pairs)

## Ornstein-Uhlenbeck

### ✓ Uhlenbeck, G. E.; Ornstein, L. S. (1930): *On the Theory of the Brownian Motion*

- **Quelle:** Physical Review 36, 823–841 · [10.1103/PhysRev.36.823](https://doi.org/10.1103/PhysRev.36.823)
- **Mathematische Grundlage:** dX = θ(μ − X)dt + σ dW; diskret als AR(1).
- **Ergebnisse (laut Abstract/Quelle):** Ursprung des OU-Prozesses.
- **Schwächen (eigene Einschätzung):** Physikalischer Kontext; Anwendung auf Preise setzt Stationarität voraus.
- **Verwendung im Projekt:** analytics/timeseries.py: fit_ou (Halbwertszeit von Spreads)

## Kointegration

### ✓ Engle, R. F.; Granger, C. W. J. (1987): *Co-Integration and Error Correction: Representation, Estimation, and Testing*

- **Quelle:** Econometrica 55(2), 251–276 · [10.2307/1913236](https://doi.org/10.2307/1913236)
- **Mathematische Grundlage:** Zwei-Stufen-Verfahren: OLS-Gleichgewicht, Einheitswurzeltest der Residuen.
- **Ergebnisse (laut Abstract/Quelle):** Repräsentationstheorem; Tests mit Monte-Carlo-Kritikwerten.
- **Schwächen (eigene Einschätzung):** Normalisierungsabhängig; geringe Power in kurzen Fenstern.
- **Verwendung im Projekt:** strategies/daily.py: pairs_trading (rollierendes Kointegrations-Gate)

## Einheitswurzeltest

### ✓ Dickey, D. A.; Fuller, W. A. (1979): *Distribution of the Estimators for Autoregressive Time Series with a Unit Root*

- **Quelle:** Journal of the American Statistical Association 74(366a), 427–431 · [10.1080/01621459.1979.10482531](https://doi.org/10.1080/01621459.1979.10482531)
- **Mathematische Grundlage:** t-Statistik für ρ = 1 mit nichtstandardisierter Grenzverteilung.
- **Ergebnisse (laut Abstract/Quelle):** Grundlage des (A)DF-Tests.
- **Schwächen (eigene Einschätzung):** Geringe Power gegen nahe-Einheitswurzel-Alternativen.
- **Verwendung im Projekt:** analytics/timeseries.py: adf_kpss

## Stationaritätstest

### ✓ Kwiatkowski, D.; Phillips, P. C. B.; Schmidt, P.; Shin, Y. (1992): *Testing the null hypothesis of stationarity against the alternative of a unit root*

- **Quelle:** Journal of Econometrics 54(1–3), 159–178 · [10.1016/0304-4076(92)90104-Y](https://doi.org/10.1016/0304-4076(92)90104-Y)
- **Mathematische Grundlage:** LM-Statistik der Partialsummen der Residuen; Nullhypothese Stationarität.
- **Ergebnisse (laut Abstract/Quelle):** Komplementär zu ADF.
- **Schwächen (eigene Einschätzung):** Bandbreitenwahl; Größenverzerrung bei hoher Persistenz.
- **Verwendung im Projekt:** analytics/timeseries.py: adf_kpss

## Autokorrelationstest

### ✓ Ljung, G. M.; Box, G. E. P. (1978): *On a Measure of Lack of Fit in Time Series Models*

- **Quelle:** Biometrika 65(2), 297–303 · [10.1093/biomet/65.2.297](https://doi.org/10.1093/biomet/65.2.297)
- **Mathematische Grundlage:** Q = n(n+2) Σ ρ̂²_k/(n−k) ~ χ²_m.
- **Ergebnisse (laut Abstract/Quelle):** Verbesserte Portmanteau-Statistik ggü. Box-Pierce.
- **Schwächen (eigene Einschätzung):** Lag-Wahl; unter Heteroskedastie verzerrt.
- **Verwendung im Projekt:** analytics/timeseries.py: ljung_box (Renditen und quadrierte Renditen)

## Normalitätstest

### ✓ Jarque, C. M.; Bera, A. K. (1980): *Efficient tests for normality, homoscedasticity and serial independence of regression residuals*

- **Quelle:** Economics Letters 6(3), 255–259 · [10.1016/0165-1765(80)90024-5](https://doi.org/10.1016/0165-1765(80)90024-5)
- **Mathematische Grundlage:** JB = n/6·(S² + (K−3)²/4) ~ χ²₂.
- **Ergebnisse (laut Abstract/Quelle):** LM-basierter, einfach berechenbarer Test.
- **Schwächen (eigene Einschätzung):** Bei großen n praktisch immer signifikant.
- **Verwendung im Projekt:** analytics/stats.py: normality

## Strukturbrüche

### ✓ Killick, R.; Fearnhead, P.; Eckley, I. A. (2012): *Optimal Detection of Changepoints With a Linear Computational Cost*

- **Quelle:** Journal of the American Statistical Association 107(500), 1590–1598 · [10.1080/01621459.2012.737745](https://doi.org/10.1080/01621459.2012.737745)
- **Mathematische Grundlage:** PELT: penalisierte Kostenminimierung mit Pruning → O(n).
- **Ergebnisse (laut Abstract/Quelle):** Exakte Segmentierung mit linearer Laufzeit.
- **Schwächen (eigene Einschätzung):** Penalty-Wahl bestimmt Anzahl der Brüche; ex-post-Verfahren (nicht kausal).
- **Verwendung im Projekt:** analytics/timeseries.py: change_points (nur deskriptiv), CUSUM online

## Mutual Information

### ✓ Kraskov, A.; Stögbauer, H.; Grassberger, P. (2004): *Estimating mutual information*

- **Quelle:** Physical Review E 69, 066138 · [10.1103/PhysRevE.69.066138](https://doi.org/10.1103/PhysRevE.69.066138)
- **Mathematische Grundlage:** k-Nächste-Nachbarn-Schätzer (KSG) der Transinformation.
- **Ergebnisse (laut Abstract/Quelle):** Nahezu unverzerrt für unabhängige Variablen.
- **Schwächen (eigene Einschätzung):** Wahl von k; Rauschen in Finanzdaten → Permutationstest nötig.
- **Verwendung im Projekt:** analytics/timeseries.py: mutual_information (mit Permutationstest)

## Extremwerttheorie

### ✓ McNeil, A. J.; Frey, R. (2000): *Estimation of tail-related risk measures for heteroscedastic financial time series: an extreme value approach*

- **Quelle:** Journal of Empirical Finance 7(3–4), 271–300 · [10.1016/S0927-5398(00)00012-8](https://doi.org/10.1016/S0927-5398(00)00012-8)
- **Mathematische Grundlage:** GARCH-Filter + Generalized Pareto für Innovationen über Schwelle (POT); VaR/ES.
- **Ergebnisse (laut Abstract/Quelle):** Bessere Tail-Risikoschätzung als unbedingte Ansätze.
- **Schwächen (eigene Einschätzung):** Schwellenwahl; wenige Exzedenten.
- **Verwendung im Projekt:** analytics/timeseries.py: evt_pot

### ✓ Pickands, J. (1975): *Statistical Inference Using Extreme Order Statistics*

- **Quelle:** Annals of Statistics 3(1), 119–131 · [10.1214/aos/1176343003](https://doi.org/10.1214/aos/1176343003)
- **Mathematische Grundlage:** GPD als Grenzverteilung von Exzedenten; Pickands-Schätzer.
- **Ergebnisse (laut Abstract/Quelle):** Grundlage der Peaks-over-Threshold-Methode.
- **Schwächen (eigene Einschätzung):** Hohe Varianz des Schätzers.
- **Verwendung im Projekt:** evt_pot (GPD-Fit)

### ✓ Hill, B. M. (1975): *A Simple General Approach to Inference About the Tail of a Distribution*

- **Quelle:** Annals of Statistics 3(5), 1163–1174 · [10.1214/aos/1176343247](https://doi.org/10.1214/aos/1176343247)
- **Mathematische Grundlage:** ξ̂ = (1/k) Σ log(X_(i)/X_(k+1)).
- **Ergebnisse (laut Abstract/Quelle):** Hill-Schätzer des Tail-Index.
- **Schwächen (eigene Einschätzung):** Stark von k abhängig.
- **Verwendung im Projekt:** evt_pot (Hill-Vergleich)

## ML

### ✓ Breiman, L. (2001): *Random Forests*

- **Quelle:** Machine Learning 45, 5–32 · [10.1023/A:1010933404324](https://doi.org/10.1023/A:1010933404324)
- **Mathematische Grundlage:** Bagging + zufällige Merkmalsauswahl je Split.
- **Ergebnisse (laut Abstract/Quelle):** Generalisierungsfehler konvergiert mit zunehmender Baumzahl.
- **Schwächen (eigene Einschätzung):** Bei niedrigem Signal-Rausch-Verhältnis Overfitting über Feature-Auswahl möglich.
- **Verwendung im Projekt:** ml/models.py: random_forest

### ✓ Chen, T.; Guestrin, C. (2016): *XGBoost: A Scalable Tree Boosting System*

- **Quelle:** Proceedings of the 22nd ACM SIGKDD Conference (KDD '16) · [10.1145/2939672.2939785](https://doi.org/10.1145/2939672.2939785)
- **Mathematische Grundlage:** Gradient Boosting mit Regularisierung, sparsity-aware Splits, gewichteter Quantil-Sketch.
- **Ergebnisse (laut Abstract/Quelle):** Skalierbar, sehr schnell.
- **Schwächen (eigene Einschätzung):** Viele Hyperparameter.
- **Verwendung im Projekt:** ml/models.py: xgboost

### ✓ Ke, G.; Meng, Q.; Finley, T.; Wang, T.; Chen, W.; Ma, W.; Ye, Q.; Liu, T.-Y. (2017): *LightGBM: A Highly Efficient Gradient Boosting Decision Tree*

- **Quelle:** Advances in Neural Information Processing Systems 30, 3146–3154 · [Link](https://proceedings.neurips.cc/paper/2017/file/6449f44a102fde848669bdd9eb6b76fa-Paper.pdf)
- **Mathematische Grundlage:** Gradient-based One-Side Sampling (GOSS), Exclusive Feature Bundling (EFB).
- **Ergebnisse (laut Abstract/Quelle):** >20× schneller als konventionelles GBDT bei nahezu gleicher Genauigkeit.
- **Schwächen (eigene Einschätzung):** Wie GBDT generell.
- **Verwendung im Projekt:** ml/models.py: lightgbm, Quantilregression q10/q50/q90

### ✓ Hochreiter, S.; Schmidhuber, J. (1997): *Long Short-Term Memory*

- **Quelle:** Neural Computation 9(8), 1735–1780 · [10.1162/neco.1997.9.8.1735](https://doi.org/10.1162/neco.1997.9.8.1735)
- **Mathematische Grundlage:** Gated Memory Cell mit konstantem Fehlerfluss.
- **Ergebnisse (laut Abstract/Quelle):** Lernt lange Zeitabhängigkeiten.
- **Schwächen (eigene Einschätzung):** Datenhungrig; bei Finanzrenditen kaum Signal.
- **Verwendung im Projekt:** ml/models.py: _lstm_predict

### ✓ Lim, B.; Arık, S. Ö.; Loeff, N.; Pfister, T. (2021): *Temporal Fusion Transformers for interpretable multi-horizon time series forecasting*

- **Quelle:** International Journal of Forecasting 37(4), 1748–1764 · [10.1016/j.ijforecast.2021.03.012](https://doi.org/10.1016/j.ijforecast.2021.03.012)
- **Mathematische Grundlage:** Variable-Selection-Netze, LSTM-Encoder, interpretierbare Multi-Head-Attention, Quantil-Loss.
- **Ergebnisse (laut Abstract/Quelle):** Verbesserungen ggü. Benchmarks auf mehreren Datensätzen.
- **Schwächen (eigene Einschätzung):** Hoher Rechen-/Datenbedarf; in diesem Projekt (noch) nicht implementiert, da einfachere Modelle keinen OOS-Mehrwert zeigten.
- **Verwendung im Projekt:** Roadmap (nicht implementiert, Begründung im Research Log)

## ML in Finance

### ✓ Gu, S.; Kelly, B.; Xiu, D. (2020): *Empirical Asset Pricing via Machine Learning*

- **Quelle:** Review of Financial Studies 33(5), 2223–2273 · [10.1093/rfs/hhaa009](https://doi.org/10.1093/rfs/hhaa009)
- **Mathematische Grundlage:** Vergleich linearer Modelle, Bäume, neuronaler Netze für Risikoprämien.
- **Ergebnisse (laut Abstract/Quelle):** Bäume und neuronale Netze am besten durch nichtlineare Interaktionen; Momentum, Liquidität, Volatilität dominant.
- **Schwächen (eigene Einschätzung):** Monatlicher Querschnitt; nicht direkt auf Intraday-Zeitreihen übertragbar.
- **Verwendung im Projekt:** Benchmark-Philosophie in ml/models.py

## Performance-Maß

### ✓ Sharpe, W. F. (1966): *Mutual Fund Performance*

- **Quelle:** Journal of Business 39, 119ff. · [10.1086/294846](https://doi.org/10.1086/294846)
- **Mathematische Grundlage:** SR = (E[R] − R_f) / σ.
- **Ergebnisse (laut Abstract/Quelle):** Fondsrenditen nach Kosten im Mittel unter Markt.
- **Schwächen (eigene Einschätzung):** Symmetrisches Risikomaß.
- **Verwendung im Projekt:** backtest/metrics.py: sharpe

### ✓ Sortino, F. A.; Price, L. N. (1994): *Performance Measurement in a Downside Risk Framework*

- **Quelle:** Journal of Investing 3(3) · [10.3905/joi.3.3.59](https://doi.org/10.3905/joi.3.3.59)
- **Mathematische Grundlage:** Sortino = (E[R] − MAR) / Downside-Deviation.
- **Ergebnisse (laut Abstract/Quelle):** Bestraft nur Abwärtsvolatilität.
- **Schwächen (eigene Einschätzung):** Seitenangaben in Sekundärquellen widersprüchlich (59–64 vs. 50–58).
- **Verwendung im Projekt:** backtest/metrics.py: sortino

## Positionsgröße

### ✓ Kelly, J. L. (1956): *A New Interpretation of Information Rate*

- **Quelle:** Bell System Technical Journal (1956) · [10.1002/j.1538-7305.1956.tb03809.x](https://doi.org/10.1002/j.1538-7305.1956.tb03809.x)
- **Mathematische Grundlage:** Maximiere E[log Vermögen]; kontinuierlich f* ≈ μ/σ².
- **Ergebnisse (laut Abstract/Quelle):** Maximale Wachstumsrate = Informationsrate des Kanals.
- **Schwächen (eigene Einschätzung):** Extrem sensitiv gegenüber Schätzfehlern von μ → Bruchteil-Kelly.
- **Verwendung im Projekt:** Dashboard Risk Management: Kelly-Hebel

## Ausführung / Marktimpact

### ✓ Almgren, R.; Chriss, N. (2001): *Optimal execution of portfolio transactions*

- **Quelle:** Journal of Risk 3(2), 5–39 · [10.21314/JOR.2001.041](https://doi.org/10.21314/JOR.2001.041)
- **Mathematische Grundlage:** Mittelwert-Varianz-optimale Liquidation mit permanentem und temporärem linearem Impact.
- **Ergebnisse (laut Abstract/Quelle):** Effizienzgrenze von Liquidationsstrategien; Liquidity-adjusted VaR.
- **Schwächen (eigene Einschätzung):** Lineares Impact-Modell; Parameter schwer schätzbar.
- **Verwendung im Projekt:** Kostenmodell (Liquiditätslimit, Slippage-Stress)
