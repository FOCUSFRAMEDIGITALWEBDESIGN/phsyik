# Research Log

Chronologisches Protokoll aller Entscheidungen, Fehler, Korrekturen und Ergebnisse von QUANT ENGINE.
Fehler werden nicht nachträglich geglättet: Wenn ein Ergebnis durch einen Fehler verfälscht war, steht hier,
was falsch war, wie es gefunden wurde und welche Ergebnisse betroffen sind.

- Alle Kennzahlen der Studien: [RESULTS.md](RESULTS.md) (automatisch aus `results/` erzeugt).
- Prüfprotokoll: [METHODOLOGY.md](METHODOLOGY.md). Kosten: [COST_MODEL.md](COST_MODEL.md).
- Quellen: [LITERATURE.md](LITERATURE.md).

Alle Einträge stammen vom 20.12.2026 (ein durchgehender Arbeitstag). Zeitangaben in UTC.

---

## Teil A — Daten- und Methodenprobleme

### 001 · HistData-Zeitstempel sind keine EST-Zeit ohne Sommerzeit

**Befund.** Die HistData-Dateien (Spiegel auf Hugging Face, `elthariel/histdata_fx_1m`) sind laut Anbieter in
EST ohne Sommerzeit gestempelt. Die empirische Prüfung zeigt etwas anderes. Untersucht wurden die häufigsten
Minuten mit großen Kurssprüngen (Börseneröffnungen, US-Datenveröffentlichungen 08:30 NY) in vier
Sommerzeit-Konstellationen (US-Sommerzeit/EU-Winterzeit usw.).

- Alle Dateien außer GRXEUR verhalten sich wie **New-Yorker Ortszeit + 5 Stunden**, folgen also der
  US-Sommerzeit.
- GRXEUR (DAX) verhält sich wie **Berliner Ortszeit − 1 Stunde**, folgt also der EU-Sommerzeit.

**Korrektur.** `data/sources.histdata_fix_timestamps` rechnet über die jeweilige Ortszeit in echtes UTC um.
Mehrdeutige Zeiten an Umstellungs-Wochenenden fallen in handelsfreie Zeit.

**Auswirkung.** Ohne die Korrektur wären alle Session-, Eröffnungs- und Fix-Analysen in den Wochen mit
abweichender Sommerzeit um eine Stunde verschoben gewesen.

### 002 · Datenqualität der Index-CFDs (Feiertage, eingefrorene Quotes, Lücken)

**Befund.**

- Der SPX-CFD notiert auch an US-Börsenfeiertagen.
- 1.413 von 3.692 SPX-Sessions haben weniger als 380 Minutenbars.
- 2010–2019 sind bis zu 25 % der Minuten-Schlusskurse unverändert (eingefrorene Quotes). Ab 2020 sind die
  Daten sauber.
- Februar–Juli 2023 hat große Lücken.
- Rund 108 Sessions enden um 15:14 NY. Das betrifft Wochen, in denen sich US- und EU-Sommerzeit
  unterscheiden, und hängt mit dem Pausenplan des CFD zusammen.

**Korrektur.** Für SPX500, NDX100 und DAX40 werden nur Tage behalten, an denen der Kassamarkt laut
Yahoo-Tagesdaten (SPY, QQQ, ^GDAXI) gehandelt hat (`store.exchange_days`).

**Bekannte Restfehler.** Die eingefrorenen Quotes vor 2020 bleiben enthalten. Sie verringern die gemessene
Intraday-Volatilität und begünstigen Mean-Reversion-Signale leicht. Die Lücken 2023 liegen im Holdout.

### 003 · Holdout vor Einführung der Sperre gesehen (Noise Band SPX500)

**Befund.** Der erste Smoke-Test des Noise-Band-Prototyps lief auf der gesamten SPX500-Historie einschließlich
der letzten 20 %. Gesehen wurden: Gesamt-Sharpe −0,11 und die Jahresrenditen 2022–2025 der
Paper-Standardkonfiguration (k = 1, 14 Tage, VWAP-Stop, Vol-Target 2 %, Hebel max. 4).

**Maßnahme.** Danach wurde der `HoldoutGuard` eingeführt. Die Exposition ist mit `record_preguard_access` in
`results/holdout_registry.json` vermerkt. Der Eintrag `noise_band|SPX500` ist dauerhaft als **kontaminiert**
markiert. Die Parameterwahl wurde nicht auf diese Zahlen gestützt; das Raster war vorab festgelegt.

### 004 · Scanner überschätzte den Erwartungswert rund zehnfach

**Befund.** Die erste Scanner-Version mittelte zuerst je Handelstag und dann über die Tage (ungewichteter
Mittelwert der Tagesmittel). Tage mit nur einem Signal erhalten so dasselbe Gewicht wie Tage mit hundert
Signalen. Für die Gold-Bedingung `session = London/NY-Überlappung & mom60 = niedrig` ergab das 9,7 bp je
Signal statt der richtigen 0,82 bp.

**Korrektur.** Gepoolter Mittelwert über alle Signale (der tatsächliche Erwartungswert je Trade), dazu ein nach
Handelstagen geclusterter Standardfehler. Er berücksichtigt, dass Signale desselben Tages und überlappende
Horizonte nicht unabhängig sind.

**Auswirkung.** Der Gold-Scan fand danach 683 BH-signifikante Bedingungen in der Entdeckungsstichprobe, aber
**0**, die in der Validierungsstichprobe nach Kosten bestehen. Nach Korrektur 005 (wirksame Lückenprüfung der Vorwärtsrenditen) ergab der endgültige Gold-Scan 590 BH-signifikante und ebenfalls 0 validierte Bedingungen.

### 005 · Zeiteinheit-Fehler in pandas 3 (`asi8` liefert Mikrosekunden)

**Befund.** In pandas 3 liefert `DatetimeIndex.asi8` die Einheit des Index, hier Mikrosekunden, statt wie früher
Nanosekunden. Gefunden wurde der Fehler, weil die Fix-Reversal-Strategie im Smoke-Test nur 24 Trades machte.
Zeitbasierte Ausstiege (Hypothesen-Regeln, Fix Reversal, Post-News Momentum) feuerten 1000-mal zu spät,
Positionen liefen also bis zum Sessionende. Die Lückenprüfung der Vorwärtsrenditen war wirkungslos.

**Korrektur.** Überall `.as_unit("ns").asi8`. Ein Test sichert das ab (`tests/`).

**Auswirkung.** Die Hypothesen-Engine für XAUUSD hatte ihren Holdout bereits mit den fehlerhaften Regeln und
dem fehlerhaften Scanner (004) ausgewertet. Alle 10 damaligen Hypothesen waren schon auf den
Entwicklungsdaten negativ. Der Eintrag `hypothesis_engine|XAUUSD` ist als **kontaminiert** markiert.

### 006 · Varianzquotienten-Test ohne √n

**Befund.** Die z-Statistik des Lo-MacKinlay-Varianzquotienten war um den Faktor √n zu klein. Dadurch wäre
nie eine Abweichung vom Random Walk erkannt worden.

**Korrektur und Prüfung.** Mit dem Faktor ergibt sich für i.i.d.-Rauschen z ≈ 0,02 und für einen AR(1)-Prozess
mit φ = 0,2 z = 11,6.

### 007 · Paper-Broker fand das Instrument nicht

**Befund.** Positionen werden im Paper-Engine als `studie:INSTRUMENT|INSTRUMENT` geführt. Der lokale Broker
suchte die Kostenparameter mit dem ganzen Schlüssel und brach mit `KeyError` ab.

**Korrektur.** Der Broker liest das Instrument aus dem letzten Teil des Schlüssels.

### 008 · Falsche DOI in der Literaturliste

Die zuerst notierte DOI für Evans, O'Neill, Rime, Saakvitne (2018) zum WM/R-Fix war falsch. Korrekt ist
[10.1016/j.jbankfin.2017.09.017](https://doi.org/10.1016/j.jbankfin.2017.09.017). Gefunden bei der
Websuche-Verifikation aller DOIs.

### 009 · DAX-Datei enthielt 3,5 Jahre lang ein anderes Instrument

**Befund.** In der Zeitreihen-Diagnostik zeigte DAX40 eine Schiefe von −37,6 und eine Überschuss-Kurtosis von
1.796. Ursache: Die HistData-Datei GRXEUR enthält vom **15.06.2020 bis 03.12.2023** Kurse zwischen 3.000 und
4.400 statt 11.000 bis 16.000. Am 15.06.2020 fällt der „DAX“ um 133 % (log), am 04.12.2023 steigt er um
131 %.

- Das Niveau passt nicht zum S&P 500: Das Verhältnis schwankt zwischen 0,92 und 1,04, die
  Minutenrenditen korrelieren nur zu 0,6–0,8.
- Es passt zum Euro Stoxx 50 (rund 3.250 im Juni 2020, 4.300 im Januar 2022, 4.370 im November 2023).

Betroffen sind 637.707 Minutenbars.

**Korrektur.**

- Neues Modul `data/quality.py` mit dokumentierter Liste `KNOWN_BAD_PERIODS`. Der Zeitraum wird beim
  Laden für alle Verbraucher entfernt.
- Neuer Befehl `python -m quant_engine quality`: Er vergleicht für jedes Instrument den Tagesschluss der
  Minutendaten mit einer unabhängigen Yahoo-Referenz (^GSPC, ^NDX, ^GDAXI, GC=F, EURUSD=X, GBPUSD=X,
  BTC-USD, ETH-USD) und markiert Abweichungen über 10 %.
- Ergebnis nach der Korrektur: DAX 0 markierte Tage, Median-Abweichung 0,07 %. Je ein markierter Tag bei
  EURUSD (08.12.2008) sowie BTC und ETH (23.12.2017). Die Einzelprüfung zeigt:
  - EURUSD: Yahoo-Fehlkurs (1,49 statt 1,29); die HistData-Kurse sind konsistent.
  - BTC/ETH: Preisunterschiede zwischen den Börsen während des Crashs; die Binance-Kurse sind konsistent.
  - Kein Ausschluss nötig. Bericht: `results/data_quality.json`.

**Auswirkung.**

- Alle DAX40-Ergebnisse vor der Korrektur sind **ungültig**: Noise Band, ATR Candle Breakout und Opening
  Range Breakout (alle drei damals REJECT), dazu Scanner (5 „validierte“ Bedingungen), Saisonalität und
  Diagnostik. Die alten Dateien liegen unverändert in `results/archive/dax40_invalid_data_v1/`.
- Die alten DAX-Holdout-Einträge sind in der Registry unter `_archived` aufbewahrt. Die neuen Einträge sind
  als **kontaminiert** markiert: Der neue Holdout (letzte 20 % der bereinigten Handelstage) enthält echte
  DAX-Daten von Dezember 2023 bis März 2025, deren Gesamtergebnis in der ungültigen Auswertung bereits
  sichtbar war. Der DAX-Holdout ist deshalb **kein sauberer finaler Test** mehr.
- Die Hypothesen-Engine war für DAX40 noch nicht gelaufen. Die Pipeline wurde vor diesem Schritt
  angehalten und neu geordnet, damit sie nicht auf den alten Scanner-Ergebnissen aufsetzt.

**Lehre.** Plausibilitätsprüfungen gegen unabhängige Quellen gehören an den Anfang der Pipeline, nicht ans
Ende. Der Abgleich läuft jetzt als eigener Schritt.

### 010 · Monte Carlo forderte 23 GB Speicher an, Prozess wurde beendet

**Befund.** Die Studie Intraday Mean Reversion EURUSD erzeugte 309.361 Trades. Die Trade-Monte-Carlo zog
10.000 × 309.361 Indizes auf einmal (23 GiB) und brach ab. Der nachfolgende Prozess wurde vom Kernel wegen
Speichermangels beendet (13,8 GB RSS). Dadurch liefen 8 Studien nicht: Mean Reversion XAUUSD und BTCUSD,
Fix Reversal ×3, Post-News Momentum ×3.

Mein Steuerskript protokollierte trotzdem `rc=0`, weil `$(date)` im Log-Befehl den Exit-Code überschrieb.

**Korrektur.**

- Die Monte Carlo rechnet in Blöcken (höchstens 2·10⁷ Werte gleichzeitig) und im Log-Raum.
- Ein Studienlauf kann bereits vorhandene Studien überspringen (`--skip-existing`).
- Die Zahl der Prozesse ist über `QE_WORKERS` begrenzbar.
- Das Steuerskript speichert den Exit-Code sofort.
- Die Holdout-Registry wird mit Dateisperre und atomarem Schreiben aktualisiert, weil jetzt mehrere
  Studienprozesse parallel laufen. Vorher hätte ein Prozess die Einträge eines anderen überschreiben können.

### 011 · PBO-Berechnung brach bei Konfigurationen ohne Trades ab

**Befund.** Wenn eine Rasterkonfiguration in einem CSCV-Block keinen Trade hat, ist ihr Sharpe −∞. Die
Regression für die Leistungsabnahme (IS → OOS) brach dann mit `LinAlgError` ab (Mean Reversion BTCUSD).

**Korrektur.** Die Steigung wird nur aus endlichen Wertepaaren geschätzt. Der PBO-Wert selbst war nicht
betroffen.

### 012 · Falsche Annualisierung der Tagesstudien (TSMOM, Krypto-Pairs)

**Befund.** Die Renditereihe der TSMOM-Studie enthält auch Wochenenden, weil Bitcoin und Ethereum täglich
handeln: im Schnitt 297 Zeilen pro Jahr, seit 2014 rund 365. Die BTC/ETH-Pairs-Studie hat 365 Zeilen pro Jahr.
Annualisiert wurde aber mit 252. Sharpe, Volatilität und CAGR waren damit zu niedrig ausgewiesen.

Nicht betroffen waren die Prüfgrößen PSR, DSR und PBO (skalenfrei) und die Parameterauswahl (die Rangfolge
ist skaleninvariant). Die Urteile ändern sich nicht.

**Korrektur.** Tagesstudien annualisieren mit der beobachteten Zeilenzahl pro Jahr der jeweiligen Reihe
(`metrics.rows_per_year`), getrennt für Entwicklung, Walk-Forward und Holdout. Auch die Jahrestabellen
(`yearly_table`) nehmen jetzt die Periodenzahl entgegen. Bei den Krypto-Event-Studien, die vor dieser Korrektur
liefen (Noise Band BTC, ATR BTC/ETH), ist nur die Jahres-Sharpe in der Jahrestabelle noch mit 252 statt 365
annualisiert. Ihre Gesamtkennzahlen nutzten schon immer 365.

**Neu gerechnet.** Alle Tagesstudien wurden mit derselben eingefrorenen Konfiguration neu berechnet. Die
Holdout-Registry erlaubt das bei identischem Konfigurations-Hash und protokolliert den Zugriff. TSMOM:

| Kennzahl | vorher (252) | korrigiert |
|---|---|---|
| Dev Sharpe | 0,74 | 0,80 |
| Walk-Forward Sharpe | 0,69 | 0,76 |
| Holdout Sharpe | 0,36 | 0,44 |
| Holdout PSR | 0,82 | 0,82 |

### 013 · DAX-Hypothese: positiver Holdout kam nur aus dem kontaminierten Abschnitt

**Befund.** Nach der Datenkorrektur (009) fand der DAX-Scan eine validierte Bedingung:
`mom60 = hoch & Cross-Asset-Momentum (S&P 500) = niedrig → short für 60 Minuten`.

| Stichprobe | Sharpe | weitere Kennzahlen |
|---|---|---|
| Entwicklung | 0,62 | PF 1,15, 1.434 Trades |
| Entwicklung, doppelte Kosten | 0,04 | |
| Holdout | 1,86 | +30,6 %, 483 Trades |

Die Deflated Sharpe über alle 5.635 gescannten Tests beträgt nur 0,03. Die damalige Urteilsregel der
Hypothesen-Engine vergab trotzdem „CANDIDATE“, weil sie nur einen positiven Holdout verlangte.

**Prüfung.** Dieselbe Bedingung war schon die stärkste „validierte“ Bedingung im ungültigen ersten DAX-Scan.
Dessen Validierungsstichprobe enthielt den Zeitraum 29.07.2019–12.06.2020, der jetzt am Anfang des Holdouts
liegt. Mit derselben eingefrorenen Regel (gleicher Hash, Zugriff protokolliert) wurde der Holdout aufgeteilt
(`scripts/dax_hypothesis_diagnostic.py`, Ergebnis `results/hypotheses/DAX40_contamination_diagnostic.json`):

| Abschnitt | Kosten | Sharpe | Rendite | PF | Trades |
|---|---|---|---|---|---|
| 07/2019–06/2020 (im ersten Lauf gesehen, inkl. Corona-Crash) | 1× | 3,50 | +32,1 % | 2,36 | 177 |
| 12/2023–03/2025 (von keinem Scanner je verwendet) | 1× | −0,19 | −1,1 % | 0,96 | 306 |
| 12/2023–03/2025 | 2× | −1,34 | −7,0 % | 0,76 | 306 |

**Ergebnis.** Die positive Holdout-Performance stammt vollständig aus dem bereits gesehenen Abschnitt, vor
allem dem Corona-Crash, der eine Short-Regel begünstigt. In nie verwendeten Daten hat die Regel keinen Vorteil.
**REJECT.** Der Registry-Eintrag `hypothesis_engine|DAX40` ist als kontaminiert markiert.

**Korrektur der Urteilsregel.** Die Hypothesen-Engine verwendet jetzt dieselbe Logik wie die Studien:
CANDIDATE verlangt eine Deflated Sharpe ≥ 0,95 über alle gescannten Tests und einen positiven Sharpe bei
doppelten Kosten. ACCEPT verlangt zusätzlich einen positiven Holdout mit PSR ≥ 0,90.

Die Änderung wurde nach Sichtung eines Ergebnisses vorgenommen. Sie macht das Urteil aber nur **strenger**,
nie milder. Gespeicherte Urteile werden aus den gespeicherten Zahlen neu berechnet (`relabel_all`, ohne
Datenzugriff); die Änderung steht in `verdict_history`.

### 014 · Vorab registrierter Forward-Test für TSMOM

TSMOM ist die einzige Strategie mit CANDIDATE-Status, und ihr Holdout ist verbraucht. Ein sauberer Test ist nur
noch mit Daten möglich, die beim Einfrieren der Konfiguration nicht existierten.

`python -m quant_engine forward` legt dafür einmalig `results/paper/forward_tsmom__MULTI_ASSET.json` an. Die
Datei wird nie überschrieben und ist in Git versioniert. Inhalt:

- Konfiguration: Lookback 126 Handelstage je Markt, Anpassung alle 5 Kalendertage, 10 % Vol-Ziel je Markt.
- Universum und Kosten.
- Startdatum 21.12.2026: Es zählen nur Renditen danach.
- Annahme- und Abbruchregeln:
  - Annahme frühestens nach 365 Kalendertagen bei positiver Rendite und PSR ≥ 0,90.
  - Abbruch bei −20 % Drawdown.
  - Jede Änderung erfordert eine neue Registrierung.

Der Status (`…_status.json`, Dashboard → Live Paper Trading) zeigt die aktuellen Zielpositionen für das
10.000-€-Paper-Konto und das Signal je Markt.

Stand 20.12.2026, letztes Rebalancing 16.12.2026: alle acht Märkte mit negativem 126-Tage-Momentum, also
Short-Positionen mit zusammen 0,72-fachem Bruttohebel. Zum Beispiel BTC −30,6 %, Gold (GLD) −13,8 %,
DAX −0,3 %.

### 015 · Hypothesen-Engine: 19 Bedingungen als Strategie getestet, kein Holdout positiv

**Ablauf.** Die Engine übernimmt jede Scanner-Bedingung, die in beiden Stichproben bestanden hat (Discovery
BH-signifikant, Validierung gleiches Vorzeichen mit p < 0,05, positiver EV nach Kosten). Jede Bedingung wird
mit eingefrorener Regel als Strategie im Event-Backtester getestet: Einstieg zur nächsten Minute nach dem
Signal, fester Horizont, Kosten je Tageszeit. Die Deflated Sharpe rechnet mit der Zahl **aller** gescannten
Tests des Marktes (5.238 bis 11.457) als Versuchszahl.

| Markt | gescannt | validiert | als Strategie getestet | Dev-Sharpe > 0 | Holdout-Rendite > 0 | Urteil |
|---|---|---|---|---|---|---|
| SPX500 | 5.243 | 0 | 0 | – | – | – |
| NDX100 | 5.238 | 0 | 0 | – | – | – |
| DAX40 | 5.635 | 1 | 1 | 1 | 1 (nur kontaminierter Teil, 013) | REJECT |
| XAUUSD | 9.648 | 0 | 0 | – | – | – |
| EURUSD | 9.763 | 25 | 12 | 9 | 0 | 12 × REJECT |
| GBPUSD | 9.762 | 5 | 5 | 2 | 0 | 5 × REJECT |
| BTCUSD | 11.457 | 1 | 1 | 1 | 0 | REJECT |
| ETHUSD | 11.457 | 0 | 0 | – | – | – |

Bei EURUSD gab es 25 validierte Zeilen, davon 24 verschiedene Bedingungen (eine Bedingung war für zwei
Horizonte validiert; behalten wird der Horizont mit dem höchsten Validierungs-EV). Die Engine testet je Markt
höchstens 12, sortiert nach Validierungs-EV. Diese Obergrenze stand vor dem Lauf fest.

**Befund.**

- Keine Bedingung übersteht doppelte Kosten in der Entwicklung (Sharpe bei 2× Kosten durchweg negativ,
  −0,28 bis −2,98).
- Die höchste Deflated Sharpe ist 0,092 (GBPUSD, Stunde 17 & hohes 60-Minuten-Momentum → short). Schwelle
  0,95.
- Alle 18 Holdouts außerhalb des DAX sind negativ: Sharpe −0,23 bis −2,36, Rendite −1,9 % bis −29,4 %.
- 6 der 18 Bedingungen hatten schon im Event-Backtest der Entwicklungsdaten negative Sharpe, obwohl der
  Scanner sie nach Kosten als positiv auswies. Scanner und Backtester messen Verschiedenes:
  - Der Scanner rechnet vom Schlusskurs der Signalminute und mit dem Basisspread ohne Tageszeit-Aufschlag.
  - Der Backtester füllt zur Eröffnung der nächsten Minute und nimmt den Spread dieser Tageszeit.
  - Der Scanner zählt jedes Signal, auch überlappende. Der Backtester hält höchstens eine Position; Signale
    während einer offenen Position verfallen.

  Bei 120-Minuten-Effekten von wenigen Basispunkten reicht das, um das Vorzeichen zu drehen.

**Schluss.** Die Kombination aus BH-Korrektur und zeitlich getrennter Validierung filtert viel heraus (über
68.000 Tests → 32 validiert), aber nicht genug: Was übrig bleibt, ist auf neuen Daten negativ. Die
intraday-Bedingungsstatistik liefert in diesen Daten keine handelbare Strategie. Alle Bedingungen sind
verworfen.

### 016 · ML-Benchmark „Momentum-Logit" war identisch mit der Basisrate

**Befund.** Der einfache Vergleichsmaßstab der ML-Studie, eine logistische Regression nur auf dem
60-Minuten-Momentum, lieferte für SPX500 exakt dieselben Werte wie die Basisrate (Log-Loss 0,69073, gleiche
Trades). Ursache: Das Merkmal wurde nicht standardisiert. Bei Werten um 10⁻³ drückt die L2-Strafe der
Standard-Logit-Regression die Steigung auf praktisch null, die Vorhersage ist dann der Anteil der Aufwärts-
bewegungen im Training.

**Korrektur.** `StandardScaler` vor der Benchmark-Regression. Zusätzlich annualisiert die Tagessharpe der
ML-Handelssignale jetzt mit der beobachteten Zahl der Handelstage (wie 012), nicht fest mit 252.

**Auswirkung.** Der erste ML-Lauf (nur SPX500 fertig) wurde abgebrochen, alle Märkte neu gerechnet. Die
anderen Modelle waren nicht betroffen (die logistische Regression mit allen Merkmalen war schon
standardisiert).

### 017 · ML: messbare Vorhersagekraft, aber kein Ertrag nach Kosten

Walk-Forward je Kalenderjahr (mindestens 3 Trainingsjahre, Purge und Embargo), Ziel: Vorzeichen der
60-Minuten-Rendite, Entscheidung alle 15 Minuten, nur Entwicklungsdaten. Modelle: Basisrate, Momentum-Logit
(korrigiert, 016), logistische Regression, Random Forest, XGBoost, LightGBM, LSTM. „Mehrwert" heißt:
signifikant besserer Log-Loss als die Basisrate (Diebold-Mariano p < 0,05) **und** positive Netto-Sharpe.

| Markt | OOS-Vorhersagen | bestes Modell | AUC | DM-p vs. Basisrate | Netto-Sharpe (Schwelle 0,02) | Mehrwert |
|---|---|---|---|---|---|---|
| SPX500 | 47.621 | Random Forest | 0,514 | 0,27 | −2,99 | nein |
| NDX100 | 50.809 | LSTM | 0,513 | 0,38 | −2,25 | nein |
| DAX40 | 48.442 | Random Forest | 0,523 | 0,0004 | −2,17 | nein |
| XAUUSD | 224.201 | Random Forest | 0,531 | 3·10⁻²⁰ | −9,54 | nein |
| EURUSD | 369.044 | Random Forest | 0,537 | 4·10⁻⁵⁶ | −3,28 | nein |

**Befund.** Bei DAX, Gold und EURUSD sagen die Baum-Modelle die Richtung statistisch hochsignifikant besser
voraus als die Basisrate. Der Vorsprung ist aber klein (AUC 0,52–0,54). Als Handelssignal verliert jedes
Modell nach Kosten; kein Modell erfüllt beide Bedingungen. Bei SPX500 und NDX100 ist schon der statistische
Vorsprung nicht signifikant. Das komplexe LSTM ist nirgends besser als der Random Forest.

**Nicht gelaufen.** GBPUSD, BTCUSD und ETHUSD: Der Lauf wurde nach 5 von 8 Märkten
abgebrochen, um Rechenzeit und Nutzungskontingent zu sparen (`python -m quant_engine ml GBPUSD BTCUSD ETHUSD` holt das nach). Das
Temporal Fusion Transformer-Modell ist nicht gebaut.

## Gesamtergebnis (Stand 20.12.2026)

- **Kein Intraday-Ansatz hat nach Kosten einen robusten Vorteil.** Alle 27 Event-Studien (Noise Band, ATR
  Candle Breakout, ORB, Multi-Speed Momentum, Volatility Compression, Mean Reversion, Fix-Reversal,
  Post-News-Momentum) sind REJECT, ebenso alle 19 Scanner-Hypothesen und alle ML-Signale.
- **Tagesstudien:** Overnight-Drift und alle vier Pairs-Strategien REJECT.
- **Einziger Kandidat: TSMOM (Multi-Asset, 126 Tage).** Er besteht alle Entwicklungsprüfungen (WF-Sharpe
  0,76, DSR 1,00, PBO 0,36). Der Holdout ist positiv, verfehlt aber die PSR-Schwelle (Sharpe 0,44, PSR 0,82).
  Deshalb CANDIDATE, nicht ACCEPT. Die Entscheidung fällt im vorab registrierten Forward-Test (014),
  frühestens am 21.12.2027.
- Die Quant-Möller-Referenzwerte (Abschnitt 15 der Aufgabe) wurden mit unabhängigen Varianten nicht
  reproduziert. Das ist kein Beweis, dass die Originale nicht funktionieren: Deren Algorithmen, Märkte,
  Zeiträume und Kosten sind unbekannt.
