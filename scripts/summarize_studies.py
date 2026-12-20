"""Generate docs/RESULTS.md from the result files in results/.

Sections: strategy studies, conditional-probability scanner, hypothesis engine,
intraday event windows, time-series diagnostics, machine learning and regimes.
Every number in the generated file is read from a result file; nothing is typed by hand.
Sections whose result files do not exist yet are omitted.
Run:  python scripts/summarize_studies.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
STUDIES = RES / "studies"
SYMBOLS = ["SPX500", "NDX100", "DAX40", "XAUUSD", "EURUSD", "GBPUSD", "BTCUSD", "ETHUSD"]
OUT = ROOT / "docs" / "RESULTS.md"


def f(x, nd=2, pct=False):
    if x is None:
        return "–"
    try:
        x = float(x)
    except (TypeError, ValueError):
        return str(x)
    if x != x:  # NaN
        return "–"
    return f"{x * 100:.{nd - 1}f}%" if pct else f"{x:.{nd}f}"


def row(d: dict) -> dict:
    dev = d.get("dev", {}).get("summary", {}) or {}
    wf = d.get("walk_forward", {}).get("summary", {}) or {}
    ho = (d.get("holdout") or {}).get("summary", {}) or {}
    st = d.get("stress", {}) or {}
    rob = d.get("robustness", {}) or {}
    top5 = rob.get("remove_top_5pct") or {}
    return {
        "study": d["study"], "instrument": d["instrument"], "tf": d.get("timeframe", "1d"),
        "params": d.get("selected_label", ""), "n_trials": d.get("n_trials"),
        "dev_sharpe": dev.get("sharpe"), "dev_trades": dev.get("n_trades"),
        "dev_wr": dev.get("win_rate"), "dev_pf": dev.get("profit_factor"),
        "wf_sharpe": wf.get("sharpe"), "wf_psr": wf.get("psr_0"),
        "dsr": (d.get("dsr") or {}).get("dsr"), "pbo": (d.get("pbo") or {}).get("pbo"),
        "c2_sharpe": (st.get("costs_x2") or {}).get("sharpe"),
        "c3_sharpe": (st.get("costs_x3") or {}).get("sharpe"),
        "lat_sharpe": (st.get("latency_+1bar") or {}).get("sharpe"),
        "top5_pf": top5.get("profit_factor"),
        "ho_sharpe": ho.get("sharpe"), "ho_psr": ho.get("psr_0"), "ho_ret": ho.get("total_return"),
        "ho_mdd": ho.get("max_drawdown"), "ho_trades": ho.get("n_trades"), "ho_wr": ho.get("win_rate"),
        "ho_pf": ho.get("profit_factor"), "ho_boundary": (d.get("data") or {}).get("holdout_boundary"),
        "verdict": (d.get("verdict") or "").split(" ")[0], "verdict_full": d.get("verdict"), "checks": d.get("checks", {}),
        "reference": (d.get("reference") or {}).get("quant_moeller"),
    }


def main() -> None:
    rows = [row(json.loads(p.read_text())) for p in sorted(STUDIES.glob("*.json"))]
    order = {"ACCEPT": 0, "CANDIDATE": 1, "REJECT": 2}
    rows.sort(key=lambda r: (order.get(r["verdict"], 3), -(r["wf_sharpe"] or -9)))
    L = ["# Studienergebnisse (automatisch erzeugt)", "",
         "Erzeugt von `scripts/summarize_studies.py` aus `results/studies/*.json`. "
         "Alle Kennzahlen sind nach Kosten (Spread, Slippage, Kommission, Finanzierung). "
         "Sharpe annualisiert. *Dev* = Entwicklungsdaten (erste 80 %), *WF* = Walk-Forward-OOS innerhalb Dev, "
         "*Holdout* = letzte 20 %, genau einmal ausgewertet.", "",
         f"Anzahl Studien: **{len(rows)}** — ACCEPT: {sum(r['verdict']=='ACCEPT' for r in rows)}, "
         f"CANDIDATE: {sum(r['verdict']=='CANDIDATE' for r in rows)}, "
         f"REJECT: {sum(r['verdict']=='REJECT' for r in rows)}", "",
         "## Übersicht", "",
         "| Studie | Markt | TF | Dev Sharpe | WF Sharpe | WF PSR | DSR | PBO | Kosten×2 Sharpe | Holdout Sharpe | Holdout PSR | Holdout Rendite | Urteil |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['study']} | {r['instrument']} | {r['tf']} | {f(r['dev_sharpe'])} | {f(r['wf_sharpe'])} | "
                 f"{f(r['wf_psr'])} | {f(r['dsr'])} | {f(r['pbo'])} | {f(r['c2_sharpe'])} | {f(r['ho_sharpe'])} | "
                 f"{f(r['ho_psr'])} | {f(r['ho_ret'], pct=True)} | **{r['verdict_full']}** |")
    L += ["", "## Trade-Statistik (ereignisbasierte Studien)", "",
          "| Studie | Markt | Parameter | Trials | Dev Trades | Dev Trefferquote | Dev PF | PF ohne Top-5 % | Holdout Trades | Holdout Trefferquote | Holdout PF | Holdout MDD |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["dev_trades"] is None:
            continue
        L.append(f"| {r['study']} | {r['instrument']} | `{r['params']}` | {r['n_trials']} | {r['dev_trades']} | "
                 f"{f(r['dev_wr'], pct=True)} | {f(r['dev_pf'])} | {f(r['top5_pf'])} | {r['ho_trades'] if r['ho_trades'] is not None else '–'} | "
                 f"{f(r['ho_wr'], pct=True)} | {f(r['ho_pf'])} | {f(r['ho_mdd'], pct=True)} |")
    L += ["", "## Vergleich mit den unbestätigten Quant-Möller-Referenzwerten", "",
          "Die Referenzwerte sind unbestätigt, die Originalalgorithmen unbekannt. Es wurde **nicht** auf sie optimiert; "
          "sie stehen hier nur zum Vergleich.", "",
          "| Studie | Markt | Referenz Trefferquote | Referenz PF | Referenz Trades | Eigene Dev Trefferquote | Eigener Dev PF | Eigene Dev Trades | Eigener Holdout PF |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        ref = r["reference"]
        if not ref:
            continue
        L.append(f"| {r['study']} | {r['instrument']} | {f(ref.get('win_rate'), pct=True)} | {f(ref.get('profit_factor'))} | "
                 f"{ref.get('n_trades') or '–'} | {f(r['dev_wr'], pct=True)} | {f(r['dev_pf'])} | {r['dev_trades'] or '–'} | {f(r['ho_pf'])} |")
    L += ["", "## Kriterien je Studie", "",
          "✓ = erfüllt, ✗ = nicht erfüllt. Schwellen: WF PSR ≥ 0,95, DSR ≥ 0,95, PBO < 0,5, Holdout PSR ≥ 0,90, "
          "Sharpe bei doppelten Kosten > 0.", ""]
    keys = ["wf_oos_sharpe_positive", "wf_psr", "dsr", "pbo", "survives_costs_x2", "holdout_positive", "holdout_psr"]
    L.append("| Studie | Markt | " + " | ".join(keys) + " |")
    L.append("|---|---|" + "---|" * len(keys))
    for r in rows:
        L.append(f"| {r['study']} | {r['instrument']} | " +
                 " | ".join("✓" if r["checks"].get(k) else ("✗" if k in r["checks"] else "–") for k in keys) + " |")
    L += research_sections()
    OUT.write_text("\n".join(L) + "\n")
    print(f"wrote {OUT} ({len(rows)} studies)")


def _load(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def research_sections() -> list[str]:
    L: list[str] = []
    # ------------------------------------------------------------ scanner
    scans = {s: _load(RES / "scanner" / f"{s}_summary.json") for s in SYMBOLS}
    scans = {k: v for k, v in scans.items() if v}
    if scans:
        L += ["", "## Bedingter Wahrscheinlichkeits-Scanner", "",
              "Nur Entwicklungsdaten. Entdeckung/Validierung zeitlich getrennt. BH-FDR über alle Tests. "
              "*Validiert* = BH-signifikant in der Entdeckung, gleiches Vorzeichen und p < 0,05 in der Validierung, "
              "EV nach Round-Trip-Kosten in beiden Teilen positiv.", "",
              "| Markt | Dev-Ende | Split | Stichproben | Tests | BH-signifikant (Entdeckung) | Validiert | Round Trip (bp) |",
              "|---|---|---|---|---|---|---|---|"]
        for sym, v in scans.items():
            L.append(f"| {sym} | {v.get('dev_end')} | {v.get('split_day')} | {v.get('n_samples')} | {v.get('n_tests')} | "
                     f"{v.get('n_bh_significant_disc')} | {v.get('n_validated')} | {f(v.get('round_trip_cost', 0) * 1e4)} |")
    # ------------------------------------------------------------ hypotheses
    hyps = {s: _load(RES / "hypotheses" / f"{s}.json") for s in SYMBOLS}
    hyps = {k: v for k, v in hyps.items() if v}
    if hyps:
        L += ["", "## Hypothesen-Engine", "",
              "Validierte Scanner-Bedingungen werden als Regeln realistisch gebacktestet; DSR über *alle* gescannten Tests.", "",
              "| Markt | Hypothese | Dev Sharpe | Dev Trades | Dev PF | Kosten×2 Sharpe | DSR | Holdout Sharpe | Holdout PSR | Urteil |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for sym, v in hyps.items():
            if not v.get("hypotheses"):
                L.append(f"| {sym} | keine validierte Bedingung ({v.get('n_tests_scanned')} Tests) | – | – | – | – | – | – | – | – |")
            for h in v.get("hypotheses", []):
                d, ho = h.get("dev_backtest", {}), h.get("holdout", {}) or {}
                L.append(f"| {sym} | `{h['hypothesis']}` | {f(d.get('sharpe'))} | {d.get('n_trades')} | {f(d.get('profit_factor'))} | "
                         f"{f(h.get('dev_costs_x2_sharpe'))} | {f(h.get('dsr_all_tests'))} | {f(ho.get('sharpe'))} | "
                         f"{f(ho.get('psr_0'))} | **{h.get('verdict')}** |")
    # ------------------------------------------------------------ event windows
    seas = {s: _load(RES / "seasonality" / f"{s}.json") for s in SYMBOLS}
    seas = {k: v for k, v in seas.items() if v}
    if seas:
        L += ["", "## Intraday-Ereignisfenster", "",
              "Entwicklungsdaten. Fenster an jedem Handelstag zur angegebenen Uhrzeit (kein Wirtschaftskalender). "
              "*Fortsetzung* = Anteil der Tage, an denen die 60-Minuten-Rendite nach dem Anker dasselbe Vorzeichen hat "
              "wie die 30 Minuten davor; Binomialtest gegen 50 %. Mittelwert und t-Wert der Rendite 60 Minuten nach dem Anker "
              "(brutto, vor Kosten).", "",
              "| Markt | Anker | Tage | Ø Rendite +60 min (bp) | t | Fortsetzung | p (binomial) | signifikante Minuten (BH) |",
              "|---|---|---|---|---|---|---|---|"]
        for sym, v in seas.items():
            for anc, e in (v.get("events") or {}).items():
                if not e.get("n"):
                    continue
                L.append(f"| {sym} | {anc} | {e['n']} | {f(e.get('post60_mean_bps'))} | {f(e.get('post60_t'))} | "
                         f"{f(e.get('persistence_p'), pct=True)} | {f(e.get('persistence_binom_p'), 3)} | {v.get('n_minutes_bh_significant')} |")
    # ------------------------------------------------------------ analytics
    ana = {s: _load(RES / "analytics" / f"{s}.json") for s in SYMBOLS}
    ana = {k: v for k, v in ana.items() if v}
    if ana:
        L += ["", "## Zeitreihen-Diagnostik (Tagesrenditen, Entwicklungsdaten)", "",
              "| Markt | Tage | Vol p.a. | Schiefe | Exz. Kurtosis | VR(5) p | Hurst | LB(10) p Rendite | LB(10) p Rendite² | bestes Vol-Modell (AIC) | EVT ξ links | VaR 99 % (EVT) | ES 99 % (EVT) | Fourier p | Markov p (Unabh.) | MI p | P(μ>0) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for sym, a in ana.items():
            vr5 = next((x for x in a.get("variance_ratios", []) if x.get("q") == 5), {})
            lb = (a.get("ljung_box_returns") or {}).get("10", {})
            lb2 = (a.get("ljung_box_sq_returns") or {}).get("10", {})
            ret = a.get("returns", {})
            evt = a.get("evt_left", {})
            L.append(f"| {sym} | {a.get('n_days')} | {f(ret.get('ann_vol'), pct=True)} | {f(ret.get('skew'))} | "
                     f"{f(ret.get('excess_kurtosis'), 1)} | {f(vr5.get('p'))} | {f(a.get('hurst_daily'))} | "
                     f"{f(lb.get('p', lb.get('lb_pvalue')), 3)} | {f(lb2.get('p', lb2.get('lb_pvalue')), 3)} | "
                     f"{(a.get('volatility_models') or {}).get('best_by_aic', '–')} | {f(evt.get('xi'))} | "
                     f"{f(evt.get('var_0.99'), pct=True)} | {f(evt.get('es_0.99'), pct=True)} | "
                     f"{f((a.get('fourier_returns') or {}).get('fisher_p'))} | {f((a.get('markov_chain') or {}).get('p_independence'))} | "
                     f"{f((a.get('mi_lag1') or {}).get('p'))} | {f((a.get('bayes_daily_mean') or {}).get('p_gt_0'))} |")
    # ------------------------------------------------------------ ML
    mls = {s: _load(RES / "ml" / f"{s}_h60.json") for s in SYMBOLS}
    mls = {k: v for k, v in mls.items() if v}
    if mls:
        L += ["", "## Machine Learning (Walk-Forward, 60-Minuten-Horizont, Entwicklungsdaten)", "",
              "Log-Loss gegen die Basisrate (Diebold-Mariano). *Mehrwert* verlangt DM-p < 0,05, niedrigeren Log-Loss "
              "**und** positive kostenbereinigte Sharpe der Handelsregel (|p − 0,5| > 0,02).", "",
              "| Markt | Modell | Log-Loss | AUC | Trefferquote | DM p | Trades | Ø netto (bp) | Sharpe netto | Mehrwert |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for sym, m in mls.items():
            for name, r in (m.get("models") or {}).items():
                t = r.get("trade_m2", {})
                dm = r.get("dm_vs_base") or {}
                L.append(f"| {sym} | {name} | {f(r.get('logloss'), 4)} | {f(r.get('auc'), 3)} | {f(r.get('accuracy'), pct=True)} | "
                         f"{f(dm.get('p_value'), 3) if dm else '–'} | {t.get('n_trades', '–')} | {f(t.get('mean_net_bps'))} | "
                         f"{f(t.get('daily_sharpe_ann'))} | {'ja' if (m.get('adds_value_vs_base') or {}).get(name) else ('–' if name == 'base_rate' else 'nein')} |")
            q = m.get("quantile_model") or {}
            L.append(f"| {sym} | Quantil-LightGBM | Abdeckung 10–90 %: {f(q.get('coverage_10_90'), pct=True)} | "
                     f"IC(q50): {f(q.get('spearman_ic_q50'), 3)} | Ø Intervall: {f(q.get('mean_interval_width_bps'))} bp | | | | | |")
    # ------------------------------------------------------------ regimes
    reg = _load(RES / "regimes.json")
    if reg and reg.get("cells"):
        cells = reg["cells"]
        sig = reg.get("significant_positive_cells", [])
        L += ["", "## Regime-Analyse (Entwicklungsdaten, Regime um einen Tag verzögert)", "",
              f"{len(cells)} Zellen (Studie × Regime). Signifikant positive Zellen nach BH-Korrektur (Mittelwert ≠ 0): **{len(sig)}**.", ""]
        if sig:
            L += ["| Studie | Markt | Dimension | Regime | Tage | Ø Tagesrendite (bp) | Sharpe | p (BH) |",
                  "|---|---|---|---|---|---|---|---|"]
            for c in sig[:40]:
                L.append(f"| {c['study']} | {c['instrument']} | {c['dimension']} | {c['regime']} | {c['n_days']} | "
                         f"{f(c['mean_bps'])} | {f(c['sharpe'])} | {f(c.get('p_mean_zero_bh'), 3)} |")
    return L


if __name__ == "__main__":
    main()
