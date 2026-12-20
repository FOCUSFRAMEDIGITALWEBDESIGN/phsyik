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
