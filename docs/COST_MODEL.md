# Kostenmodell

Die freien 1-Minuten-Quellen (HistData, Binance-Klines) enthalten **keine Bid/Ask-Kurse**. Alle Kosten sind
daher **Modellannahmen**, keine beobachteten historischen Spreads. Sie sind für einen aktiven Privattrader
realistisch bis konservativ gewählt. Jede Strategie wird zusätzlich mit doppelten und dreifachen Kosten, mehr
Slippage und verzögerter Ausführung getestet (siehe [METHODOLOGY.md](METHODOLOGY.md)).

Code: `quant_engine/data/instruments.py` (`CostSpec`) und `quant_engine/backtest/engine.py`.

## Formel je Seite (Einstieg oder Ausstieg)

Der Ausführungspreis wird gegen den Trader verschoben um

```
half_spread = 0.5 * (spread_abs + spread_bps * 1e-4 * price) * session_mult(Uhrzeit)
slippage    = slippage_abs + slippage_bps * 1e-4 * price      (+ extra_slippage_bps im Stresstest)
Kommission  = commission_bps * 1e-4 * |Menge * Preis|
```

`session_mult` erhöht den Spread zu Uhrzeiten mit geringer Liquidität (FX und Gold um den New-Yorker
Rollover 17:00: 16 Uhr ×1,5, 17 Uhr ×3, 18 Uhr ×2, 19 Uhr ×1,5, jeweils New-York-Zeit).

## Parameter je Instrument

| Instrument | Spread | Slippage | Kommission | Finanzierungsaufschlag p.a. | Kosten je Seite* | Round Trip* |
|---|---|---|---|---|---|---|
| SPX500 (S&P 500 CFD) | 0,3 bp | 0,25 bp | 0,9 bp | 2,5 % | 1,30 bp | 2,60 bp |
| NDX100 (Nasdaq 100 CFD) | 0,4 bp | 0,3 bp | 0,9 bp | 2,5 % | 1,40 bp | 2,80 bp |
| DAX40 (DAX CFD) | 0,8 bp | 0,3 bp | 0,3 bp | 2,5 % | 1,00 bp | 2,00 bp |
| XAUUSD (Gold) | 0,30 USD | 0,05 USD | 0,25 bp | 2,5 % | 1,25 bp | 2,50 bp |
| EURUSD | 0,5 Pip | 0,1 Pip | 0,3 bp | 2,5 % | 0,62 bp | 1,24 bp |
| GBPUSD | 0,8 Pip | 0,2 Pip | 0,3 bp | 2,5 % | 0,76 bp | 1,52 bp |
| BTCUSD | 1,0 bp | 1,0 bp | 5,0 bp | 5,0 % | 6,50 bp | 13,00 bp |
| ETHUSD | 1,5 bp | 1,5 bp | 5,0 bp | 5,0 % | 7,25 bp | 14,50 bp |

\* Bei Referenzpreisen SPX 4500, NDX 15000, DAX 16000, Gold 2000 USD, EURUSD 1,10, GBPUSD 1,30, BTC 40000,
ETH 2500 und außerhalb der Rollover-Stunden. Für absolute Spreads (Gold, FX) steigen die Kosten in bp, wenn der
Preis niedriger ist (Gold bei 1200 USD: rund 1,9 bp je Seite).

Begründung der Größenordnung:

- **Indizes:** entspricht etwa einem Handel im ETF (SPY/QQQ) bzw. einem engen Index-CFD mit
  Kommission. Kommission 0,9 bp liegt über typischen Retail-ETF-Kommissionen, um Gebühren für Börsen- und
  Regulierungsabgaben abzudecken.
- **Gold und FX:** ECN-Konto mit Rohspread plus Kommission.
- **Krypto:** Taker-Gebühr 5 bp (Standardstufe eines großen Spot- bzw. Perpetual-Handelsplatzes), plus Spread
  und Slippage. Der höhere Finanzierungsaufschlag bildet typische Funding-Kosten ab.

## Finanzierung

Positionen, die über eine Sessiongrenze gehalten werden, zahlen Finanzierung auf den Nominalwert
(ACT/360). Long: Referenzzins + Aufschlag. Short: Aufschlag − Referenzzins, mindestens halber Aufschlag
(CFD/FX-Konvention). Referenzzins ist der 13-Wochen-T-Bill (`^IRX`/100, Yahoo, täglich, vorwärts gefüllt).
Vereinfachung: Für DAX und die Nicht-USD-Seite der FX-Paare wird ebenfalls der USD-Zins verwendet; der
Zinsdifferential-Carry von FX-Positionen ist damit nur grob abgebildet.

## Ausführung und Liquidität

- Entscheidung am Schluss von Bar *i*, Ausführung zur Eröffnung von Bar *i + 1 + Latenz*.
- Stops und Ziele werden innerhalb der Bar geprüft. Bei einer Lücke durch den Stop wird zum (schlechteren)
  Eröffnungskurs gefüllt. Werden Stop und Ziel in derselben Bar berührt, gilt der Stop als zuerst gefüllt.
- Intraday-Strategien werden zum Schluss der letzten Session-Bar glattgestellt.
- Wenn Volumen vorliegt (nur BTC und ETH), wird die Füllmenge auf 5 % des Bar-Volumens begrenzt.

## Kosten der Tagesdaten-Studien

Die vektorisierten Tagesstudien (`quant_engine/strategies/daily.py`: TSMOM, Overnight Drift, Pairs) belasten
jeden Umsatz (|Δ Gewicht|) mit festen Kosten je Einheit Umsatz:

| Ticker | SPY | QQQ | ^GDAXI | GLD | EURUSD=X | GBPUSD=X | BTC-USD | ETH-USD |
|---|---|---|---|---|---|---|---|---|
| bp je Umsatz | 1,3 | 1,5 | 1,5 | 2,0 | 0,8 | 1,0 | 6,5 | 7,0 |

Einschränkungen dieser Studien: keine Leerverkaufsgebühren für ETF-Shorts, keine Finanzierung der Hebelung,
FX-Spotkurse ohne Zinsdifferential (Carry). Das wird in [RESEARCH_LOG.md](RESEARCH_LOG.md) beim
TSMOM-Ergebnis diskutiert.

## Stresstests auf die Kosten

| Test | Umsetzung |
|---|---|
| Kosten ×2, ×3 | `CostSpec.scaled(2)`, `scaled(3)`: Spread, Slippage, Kommission und Finanzierungsaufschlag |
| Slippage +1 bp, +3 bp | zusätzliche Slippage je Seite |
| Latenz +1 Bar, +5 Bars | Ausführung 1 bzw. 5 Bars später |
| Bester Trades entfernt | Top 1 % und Top 5 % der Trades nach PnL entfernt |
| Zufälliges Auslassen | 10 % bzw. 25 % der Trades zufällig entfernt |
