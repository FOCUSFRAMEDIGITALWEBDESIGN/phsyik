import { useMemo, useState } from "react";
import Plot, { C, DIVERGING } from "../components/Plot";
import StudyPicker from "../components/StudyPicker";
import { Card, Check, DataTable, ErrorBox, Loading, Note, NumberInput, Select, Stat, Verdict } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct } from "../lib/format";
import { tradeStats } from "../lib/stats";
import type { J } from "../lib/types";

const METRICS = ["sharpe", "total_return", "max_dd", "n_trades"] as const;

export default function StrategyLab() {
  const [file, setFile] = useState<string | null>(null);
  const { data: r, error, loading } = useApi<J>(file ? `/api/studies/${file}` : null);
  return (
    <div className="space-y-4">
      <StudyPicker value={file} onChange={setFile} />
      {loading && !r ? <Loading /> : error ? <ErrorBox error={error} /> : r ? <Lab r={r} /> : null}
    </div>
  );
}

function Lab({ r }: { r: J }) {
  const params = Object.keys(r.grid ?? {}).filter((k) => (r.grid[k] ?? []).length > 1);
  const [px, setPx] = useState<string>(params[0] ?? "");
  const [py, setPy] = useState<string>(params[1] ?? params[0] ?? "");
  const [metric, setMetric] = useState<(typeof METRICS)[number]>("sharpe");
  const [extraBp, setExtraBp] = useState(0);
  const pxv = params.includes(px) ? px : params[0];
  const pyv = params.includes(py) ? py : params[1] ?? params[0];
  const grid: J[] = r.grid_results ?? [];

  const surface = useMemo(() => {
    if (!pxv || !pyv || !grid.length) return null;
    const xs = [...new Set(grid.map((g) => g[pxv]))].sort((a, b) => (a > b ? 1 : -1));
    const ys = [...new Set(grid.map((g) => g[pyv]))].sort((a, b) => (a > b ? 1 : -1));
    const z = ys.map((y) => xs.map((x) => {
      const cell = grid.filter((g) => g[pxv] === x && g[pyv] === y).map((g) => g[metric]).filter((v) => typeof v === "number");
      return cell.length ? cell.reduce((a: number, b: number) => a + b, 0) / cell.length : null;
    }));
    const flat = z.flat().filter((v): v is number => v !== null);
    const m = Math.max(...flat.map(Math.abs), 1e-9);
    const diverging = ["sharpe", "total_return"].includes(metric);
    return [{ type: "heatmap", x: xs.map(String), y: ys.map(String), z, colorscale: diverging ? DIVERGING : "Blues",
      zmin: diverging ? -m : undefined, zmax: diverging ? m : undefined, xgap: 2, ygap: 2,
      hovertemplate: `${pxv}=%{x}<br>${pyv}=%{y}<br>${metric} (Ø über übrige Parameter) = %{z:.4f}<extra></extra>`,
      colorbar: { tickfont: { color: C.ink2 } } }];
  }, [grid, pxv, pyv, metric]);

  const trades: number[] = useMemo(() => (r.trade_distribution?.ret_bps ?? []).map((x: number) => x / 1e4), [r]);
  const ts = useMemo(() => tradeStats(trades.map((x) => x - extraBp / 1e4)), [trades, extraBp]);
  const dev = r.dev?.summary ?? {};
  const ref = r.reference ?? {};
  const checks = r.checks ?? {};
  return (
    <div className="space-y-4">
      <Card title={<span className="flex items-center gap-2">{r.study} · {r.instrument_name ?? r.instrument} <Verdict v={r.verdict} /></span>}
        subtitle={r.description}>
        <div className="grid gap-3 text-xs md:grid-cols-3">
          <div><span className="text-ink2">Daten:</span> {r.data?.start} → {r.data?.end} · {int(r.data?.n_bars)} Bars · TF {r.timeframe}{r.rth_only ? " · nur RTH" : ""}{r.data?.vwap_proxy ? " · VWAP-Proxy (keine Volumen)" : ""}</div>
          <div><span className="text-ink2">Holdout ab:</span> {r.data?.holdout_boundary} (letzte 20 %)</div>
          <div><span className="text-ink2">Gitter:</span> {int(r.n_trials)} Konfigurationen · gewählt: <code>{r.selected_label}</code></div>
        </div>
        <div className="mt-3 flex flex-wrap gap-4">
          <Check ok={checks.wf_oos_sharpe_positive} label="WF-OOS Sharpe > 0" />
          <Check ok={checks.wf_psr} label="WF-PSR ≥ 0,95" />
          <Check ok={checks.dsr} label="DSR ≥ 0,95" />
          <Check ok={checks.pbo} label="PBO < 0,5" />
          <Check ok={checks.survives_costs_x2} label="Sharpe > 0 bei 2× Kosten" />
          <Check ok={checks.holdout_positive} label="Holdout > 0" />
          <Check ok={checks.holdout_psr} label="Holdout-PSR ≥ 0,90" />
        </div>
      </Card>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Stat label="Dev Sharpe" value={num(dev.sharpe)} />
        <Stat label="WF-OOS Sharpe" value={num(r.walk_forward?.summary?.sharpe)} />
        <Stat label="Holdout Sharpe" value={num(r.holdout?.summary?.sharpe)} />
        <Stat label="DSR" value={num(r.dsr?.dsr, 3)} hint={`${r.dsr?.n_trials} Versuche`} />
        <Stat label="PBO" value={num(r.pbo?.pbo, 3)} hint={`${int(r.pbo?.n_combinations)} CSCV-Splits`} />
        <Stat label="Dev Trades" value={int(dev.n_trades)} />
        <Stat label="Dev Win-Rate" value={pct(dev.win_rate)} />
        <Stat label="Dev Profit-Faktor" value={num(dev.profit_factor)} />
      </div>
      <Card title="Parameter-Sensitivität (Entwicklungsdaten)" subtitle="Zellwert = Mittel der Kennzahl über alle übrigen Parameter. Ein robuster Edge zeigt ein Plateau, keine isolierte Spitze."
        right={<div className="flex flex-wrap gap-3">
          <Select label="x" value={pxv} options={params} onChange={setPx} />
          <Select label="y" value={pyv} options={params} onChange={setPy} />
          <Select label="Kennzahl" value={metric} options={METRICS} onChange={setMetric} />
        </div>}>
        {surface ? <Plot data={surface as never} height={300} layout={{ xaxis: { title: { text: pxv }, type: "category" }, yaxis: { title: { text: pyv }, type: "category" } }} /> : <Note>Gitter hat weniger als zwei variierte Parameter.</Note>}
      </Card>
      <Card title="Interaktiver EV-Rechner (echte Dev-Trades)" subtitle={`EV = P(Gewinn)·Ø Gewinn − P(Verlust)·Ø Verlust − Kosten, berechnet auf ${int(trades.length)} Trade-Renditen (bezogen auf das Notional, bereits nach Modellkosten). Zusatzkosten simulieren schlechtere Ausführung.`}
        right={<NumberInput label="Zusatzkosten bp / Trade" value={extraBp} onChange={setExtraBp} step={0.25} />}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
          <Stat label="Win-Rate" value={pct(ts.winRate)} />
          <Stat label="Ø Gewinn" value={`${num(ts.avgWin * 1e4)} bp`} />
          <Stat label="Ø Verlust" value={`${num(ts.avgLoss * 1e4)} bp`} />
          <Stat label="Payoff (CRV)" value={num(ts.payoff)} />
          <Stat label="Profit-Faktor" value={num(ts.pf)} tone={ts.pf > 1 ? "good" : "bad"} />
          <Stat label="EV / Trade" value={`${num(ts.ev * 1e4)} bp`} tone={ts.ev > 0 ? "good" : "bad"} />
          <Stat label="t-Stat (Ø Trade)" value={num(ts.t)} />
          <Stat label="max. Verlustserie" value={int(ts.maxLosingStreak)} />
        </div>
        <p className="mt-2 text-[11px] text-ink2">Break-even-Zusatzkosten ≈ {num(ts.mean * 1e4 + extraBp, 2)} bp pro Trade. Ab diesem Wert ist der Erwartungswert negativ.</p>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Walk-Forward: Parameterwahl je Fenster" subtitle="Training 3 Jahre → Test 1 Jahr; die Konfiguration wird nur aus Trainingsdaten gewählt.">
          <DataTable rows={r.walk_forward?.selections ?? []} cols={[
            { key: "test_start", label: "Test von" }, { key: "test_end", label: "bis" }, { key: "param", label: "gewählt" },
            { key: "is_score", label: "IS-Score", align: "right", render: (x) => num(x.is_score, 3) },
            { key: "oos_sharpe_ann", label: "OOS Sharpe", align: "right", render: (x) => num(x.oos_sharpe_ann) },
          ]} />
        </Card>
        <Card title="Vergleichswerte (nicht als Ziel optimiert)">
          <table className="w-full text-xs tabular"><thead><tr className="text-ink2"><th className="text-left">Quelle</th><th className="text-right">Win-Rate</th><th className="text-right">PF</th><th className="text-right">Trades</th><th className="text-right">Sharpe</th></tr></thead><tbody>
            <tr className="border-t border-line/60"><td>Diese Studie: Dev</td><td className="text-right">{pct(dev.win_rate)}</td><td className="text-right">{num(dev.profit_factor)}</td><td className="text-right">{int(dev.n_trades)}</td><td className="text-right">{num(dev.sharpe)}</td></tr>
            <tr className="border-t border-line/60"><td>Diese Studie: Holdout</td><td className="text-right">{pct(r.holdout?.summary?.win_rate)}</td><td className="text-right">{num(r.holdout?.summary?.profit_factor)}</td><td className="text-right">{int(r.holdout?.summary?.n_trades)}</td><td className="text-right">{num(r.holdout?.summary?.sharpe)}</td></tr>
            {ref.quant_moeller && <tr className="border-t border-line/60"><td>Quant Möller ({ref.quant_moeller.status ?? "unbestätigt"}, Algorithmus unbekannt)</td><td className="text-right">{pct(ref.quant_moeller.win_rate, 0)}</td><td className="text-right">{num(ref.quant_moeller.profit_factor)}</td><td className="text-right">{int(ref.quant_moeller.n_trades)}</td><td className="text-right">–</td></tr>}
            {ref.paper && <tr className="border-t border-line/60"><td>Paper ({ref.paper.instrument}, {ref.paper.period})</td><td className="text-right">–</td><td className="text-right">–</td><td className="text-right">–</td><td className="text-right">{num(ref.paper.sharpe)}</td></tr>}
          </tbody></table>
          <p className="mt-2 text-[11px] text-ink2">Unterschiedliche Instrumente, Zeiträume, Kostenannahmen und Definitionen. Die Zahlen sind daher nicht direkt vergleichbar.</p>
        </Card>
      </div>
      <Card title="Alle Gitter-Konfigurationen (Entwicklungsdaten)">
        <DataTable rows={grid} cols={[
          { key: "label", label: "Konfiguration" },
          ...METRICS.map((m) => ({ key: m, label: m, align: "right" as const, render: (x: J) => (m === "n_trades" ? int(x[m]) : ["total_return", "max_dd"].includes(m) ? pct(x[m]) : num(x[m])) })),
        ]} initialSort={{ key: "sharpe", desc: true }} />
      </Card>
    </div>
  );
}
