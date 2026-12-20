"""Generate docs/RESULTS.md from the study JSON files in results/studies.

Every number in the generated file is read from a study report; nothing is typed by hand.
Run:  python scripts/summarize_studies.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "results" / "studies"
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
    OUT.write_text("\n".join(L) + "\n")
    print(f"wrote {OUT} ({len(rows)} studies)")


if __name__ == "__main__":
    main()
