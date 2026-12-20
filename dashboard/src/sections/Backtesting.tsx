import { useMemo, useState } from "react";
import Plot, { C } from "../components/Plot";
import StudyPicker from "../components/StudyPicker";
import { Card, DataTable, ErrorBox, Loading, Note, Verdict } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct } from "../lib/format";
import type { J } from "../lib/types";

export default function Backtesting() {
  const [file, setFile] = useState<string | null>(null);
  const { data: r, error, loading } = useApi<J>(file ? `/api/studies/${file}` : null);
  return (
    <div className="space-y-4">
      <StudyPicker value={file} onChange={setFile} />
      {loading && !r ? <Loading /> : error ? <ErrorBox error={error} /> : r ? <BT r={r} /> : null}
    </div>
  );
}

const SUMMARY_ROWS: [string, string, (v: unknown) => string][] = [
  ["total_return", "Gesamtrendite", (v) => pct(v)], ["cagr", "CAGR", (v) => pct(v)], ["ann_vol", "Volatilität p.a.", (v) => pct(v)],
  ["sharpe", "Sharpe", (v) => num(v)], ["sortino", "Sortino", (v) => num(v)], ["calmar", "Calmar", (v) => num(v)],
  ["max_drawdown", "Max. Drawdown", (v) => pct(v)], ["max_dd_duration_days", "längster DD (Tage)", (v) => int(v)],
  ["recovery_factor", "Recovery-Faktor", (v) => num(v)], ["es_95", "Expected Shortfall 95 % (Tag)", (v) => pct(v, 2)],
  ["psr_0", "PSR (SR>0)", (v) => num(v, 3)], ["tstat_nw", "t-Stat (Newey-West)", (v) => num(v)],
  ["equity_r2", "Equity-Stabilität R²", (v) => num(v, 3)], ["n_trades", "Trades", (v) => int(v)],
  ["win_rate", "Win-Rate", (v) => pct(v)], ["payoff_ratio", "Payoff (CRV)", (v) => num(v)],
  ["profit_factor", "Profit-Faktor", (v) => num(v)], ["expected_value", "EV / Trade", (v) => (typeof v === "number" ? `${num(v * 1e4)} bp` : "–")],
  ["max_consec_losses", "max. Verlustserie", (v) => int(v)], ["top5pct_pnl_share", "PnL-Anteil Top-5 % Trades", (v) => pct(v, 0)],
  ["avg_exposure", "Ø Exposure", (v) => pct(v)], ["costs_total", "Kosten gesamt (€ auf 10k)", (v) => num(v, 0)],
];

function BT({ r }: { r: J }) {
  const eq = useMemo(() => {
    const t: J[] = [];
    if (r.dev?.equity) t.push({ type: "scatter", mode: "lines", name: "Dev (gewählte Konfig., In-Sample)", x: r.dev.equity.t, y: r.dev.equity.equity, line: { color: C.s4, width: 1.5 } });
    if (r.walk_forward?.equity) t.push({ type: "scatter", mode: "lines", name: "Walk-Forward OOS", x: r.walk_forward.equity.t, y: r.walk_forward.equity.equity, line: { color: C.s1, width: 2 } });
    if (r.holdout?.equity) t.push({ type: "scatter", mode: "lines", name: "Holdout (unangetastet)", x: r.holdout.equity.t, y: r.holdout.equity.equity, line: { color: C.s2, width: 2 } });
    return t;
  }, [r]);
  const dd = useMemo(() => {
    const t: J[] = [];
    if (r.walk_forward?.equity) t.push({ type: "scatter", mode: "lines", name: "WF Drawdown", x: r.walk_forward.equity.t, y: r.walk_forward.equity.drawdown, line: { color: C.s1, width: 1.5 }, fill: "tozeroy", fillcolor: "rgba(51,140,237,0.15)" });
    if (r.holdout?.equity) t.push({ type: "scatter", mode: "lines", name: "Holdout Drawdown", x: r.holdout.equity.t, y: r.holdout.equity.drawdown, line: { color: C.s2, width: 1.5 }, fill: "tozeroy", fillcolor: "rgba(231,102,36,0.15)" });
    return t;
  }, [r]);
  const stress = useMemo(() => {
    const s = Object.entries((r.stress ?? {}) as Record<string, J>);
    return [{ type: "bar", x: s.map(([k]) => k), y: s.map(([, v]) => v.sharpe), marker: { color: s.map(([, v]) => ((v.sharpe ?? 0) >= 0 ? C.s1 : C.s8)) },
      hovertemplate: "%{x}<br>Sharpe %{y:.2f}<extra></extra>" }];
  }, [r]);
  const hist = useMemo(() => {
    const d = r.trade_distribution;
    if (!d?.counts) return [];
    const mids = d.edges.slice(0, -1).map((e: number, i: number) => (e + d.edges[i + 1]) / 2);
    return [{ type: "bar", x: mids, y: d.counts, marker: { color: mids.map((m: number) => (m >= 0 ? C.s1 : C.s8)) }, hovertemplate: "%{x:.1f} bp: %{y} Trades<extra></extra>" }];
  }, [r]);
  const mfe = useMemo(() => {
    const d = r.trade_distribution;
    if (!d?.mfe_bps) return [];
    return [{ type: "scatter", mode: "markers", x: d.mae_bps, y: d.mfe_bps, marker: { size: 5, color: d.ret_bps.map((x: number) => (x >= 0 ? C.s1 : C.s8)), opacity: 0.6 },
      hovertemplate: "MAE %{x:.1f} bp<br>MFE %{y:.1f} bp<extra></extra>" }];
  }, [r]);
  const dev = r.dev?.summary ?? {}, wf = r.walk_forward?.summary ?? {}, ho = r.holdout?.summary ?? {};
  const crisesDev = Object.entries((r.robustness?.crises_dev ?? {}) as Record<string, J>).map(([k, v]) => ({ period: k, sample: "Dev", ...v }));
  const crisesHo = Object.entries((r.holdout?.crises ?? {}) as Record<string, J>).map(([k, v]) => ({ period: k, sample: "Holdout", ...v }));
  const yearly = [...(r.dev?.yearly ?? []).map((y: J) => ({ ...y, sample: "Dev" })), ...(r.holdout?.yearly ?? []).map((y: J) => ({ ...y, sample: "Holdout" }))];
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-sm"><Verdict v={r.verdict} /> <span className="text-ink2">{r.study} · {r.instrument} · {r.selected_label}</span></div>
      <Note>
        Ereignisbasierter Backtester: Die Entscheidung fällt auf dem Schlusskurs der Bar, ausgeführt wird zum Open der nächsten Bar
        (zuzüglich Latenz). Stops und Ziele werden innerhalb der Bar geprüft (bei Gaps zum Open; trifft beides, gilt der Stop zuerst).
        Berücksichtigt werden Spread je Tageszeit, Slippage, Kommission, Finanzierung über Nacht, ein Liquiditätslimit und die
        Glattstellung zum Sessionende bei Intraday-Strategien. Kosten des Instruments: <code>{JSON.stringify(r.cost_model)}</code>
      </Note>
      <Card title="Equity-Kurven (Start = 1)" subtitle="Dev ist die beste von n Konfigurationen (optimistisch). WF-OOS wählt die Parameter nur aus Vergangenheitsdaten. Den Holdout sieht die Optimierung nie.">
        <Plot data={eq as never} height={340} layout={{ yaxis: { title: { text: "Equity" } } }} />
      </Card>
      <Card title="Drawdowns (out-of-sample)"><Plot data={dd as never} height={220} layout={{ yaxis: { tickformat: ".0%" } }} /></Card>
      <Card title="Kennzahlen">
        <table className="w-full text-xs tabular">
          <thead><tr className="text-ink2"><th className="text-left">Kennzahl</th><th className="text-right">Dev (In-Sample)</th><th className="text-right">Walk-Forward OOS</th><th className="text-right">Holdout</th></tr></thead>
          <tbody>
            {SUMMARY_ROWS.map(([k, label, f]) => (
              <tr key={k} className="border-t border-line/60"><td className="py-0.5">{label}</td><td className="text-right">{f(dev[k])}</td><td className="text-right">{f(wf[k])}</td><td className="text-right">{f(ho[k])}</td></tr>
            ))}
          </tbody>
        </table>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Stresstests (Dev, gewählte Konfiguration)" subtitle="Kosten ×2/×3, zusätzliche Slippage, verzögerte Ausführung">
          <Plot data={stress as never} height={260} layout={{ yaxis: { title: { text: "Sharpe" } } }} />
          <DataTable rows={Object.entries((r.stress ?? {}) as Record<string, J>).map(([k, v]) => ({ k, ...v }))} cols={[
            { key: "k", label: "Szenario" }, { key: "sharpe", label: "Sharpe", align: "right", render: (x) => num(x.sharpe) },
            { key: "total_return", label: "Rendite", align: "right", render: (x) => pct(x.total_return) },
            { key: "max_drawdown", label: "Max DD", align: "right", render: (x) => pct(x.max_drawdown) },
            { key: "profit_factor", label: "PF", align: "right", render: (x) => num(x.profit_factor) },
            { key: "win_rate", label: "Win", align: "right", render: (x) => pct(x.win_rate) },
          ]} />
          <p className="mt-2 text-xs text-ink2">Holdout bei 2× Kosten: Sharpe {num(r.holdout?.costs_x2_sharpe)}, Rendite {pct(r.holdout?.costs_x2_total_return)}</p>
        </Card>
        <Card title="Robustheit: Ausreißer & Auslassungen">
          <table className="w-full text-xs tabular"><tbody>
            {["remove_top_1pct", "remove_top_5pct"].map((k) => r.robustness?.[k] && (
              <tr key={k} className="border-t border-line/60"><td>{k === "remove_top_1pct" ? "ohne beste 1 % Trades" : "ohne beste 5 % Trades"} ({r.robustness[k].removed})</td>
                <td className="text-right">PF {num(r.robustness[k].profit_factor)}</td><td className="text-right">Ø {num(r.robustness[k].mean_ret * 1e4)} bp</td></tr>
            ))}
            {["omit_10pct", "omit_25pct"].map((k) => r.robustness?.[k] && (
              <tr key={k} className="border-t border-line/60"><td>zufällig {pct(r.robustness[k].omit_frac, 0)} der Trades ausgelassen</td>
                <td className="text-right">P(Verlust) {pct(r.robustness[k].p_loss)}</td><td className="text-right">Median-Endwert {num(r.robustness[k].final_median, 3)}</td></tr>
            ))}
          </tbody></table>
          <p className="mt-2 text-[11px] text-ink2">Beantwortet die Frage, ob wenige große Gewinner viele kleine Verluste tragen: Wird der Profit-Faktor ohne die besten 1–5 % der Trades kleiner als 1, hängt das Ergebnis an wenigen Ausreißern.</p>
          <h4 className="mb-1 mt-4 text-xs font-semibold text-ink">Krisenperioden</h4>
          <DataTable rows={[...crisesDev, ...crisesHo]} cols={[
            { key: "period", label: "Periode" }, { key: "sample", label: "Stichprobe" },
            { key: "return", label: "Rendite", align: "right", render: (x) => pct(x.return, 2) },
            { key: "max_dd", label: "Max DD", align: "right", render: (x) => pct(x.max_dd, 2) },
            { key: "days", label: "Tage", align: "right", render: (x) => int(x.days) },
          ]} />
        </Card>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Verteilung der Trade-Renditen (Dev, bp auf Notional)"><Plot data={hist as never} height={260} layout={{ bargap: 0.05, xaxis: { title: { text: "bp" } }, yaxis: { title: { text: "Trades" } } }} /></Card>
        <Card title="MFE vs. MAE je Trade" subtitle="Blau = Gewinner, Rot = Verlierer"><Plot data={mfe as never} height={260} layout={{ xaxis: { title: { text: "MAE (bp)" } }, yaxis: { title: { text: "MFE (bp)" } } }} /></Card>
      </div>
      <Card title="Jahresergebnisse">
        <DataTable rows={yearly} cols={[
          { key: "tday", label: "Jahr" }, { key: "sample", label: "Stichprobe" },
          { key: "return", label: "Rendite", align: "right", render: (x) => pct(x.return) },
          { key: "sharpe", label: "Sharpe", align: "right", render: (x) => num(x.sharpe) },
          { key: "max_dd", label: "Max DD", align: "right", render: (x) => pct(x.max_dd) },
          { key: "days", label: "Tage", align: "right", render: (x) => int(x.days) },
        ]} />
      </Card>
    </div>
  );
}
