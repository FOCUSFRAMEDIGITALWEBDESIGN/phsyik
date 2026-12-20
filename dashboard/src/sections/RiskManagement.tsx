import { useMemo, useState } from "react";
import Plot, { C } from "../components/Plot";
import StudyPicker from "../components/StudyPicker";
import { Card, ErrorBox, Loading, Note, NumberInput, Stat } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct } from "../lib/format";
import { quantile, tradeStats } from "../lib/stats";
import type { J } from "../lib/types";

export default function RiskManagement() {
  const [file, setFile] = useState<string | null>(null);
  const { data: r, error, loading } = useApi<J>(file ? `/api/studies/${file}` : null);
  const paper = useApi<J>("/api/paper/status");
  return (
    <div className="space-y-4">
      <Card title="Risikolimits des Paper-Portfolios" subtitle="Durchgesetzt durch den Risk-Manager vor jeder Order. Werte aus dem letzten Lauf bzw. Voreinstellung.">
        {paper.data?.limits || paper.data?.risk?.limits ? (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            {Object.entries((paper.data.limits ?? paper.data.risk.limits) as Record<string, number>).map(([k, v]) => (
              <Stat key={k} label={k} value={k.includes("loss") || k.includes("drawdown") ? pct(v, 1) : num(v, k.includes("orders") || k.includes("notional") ? 0 : 2)} />
            ))}
          </div>
        ) : <Note>Voreinstellung: Brutto-Hebel ≤ 2, je Instrument ≤ 1, Tagesverlustlimit 2 % (danach flat für den Tag), Kill-Switch bei −10 % vom Hoch (flat und gesperrt bis zum manuellen Reset), ≤ 200 Orders/Tag, ≤ 25.000 € pro Order.</Note>}
      </Card>
      <StudyPicker value={file} onChange={setFile} />
      {loading && !r ? <Loading /> : error ? <ErrorBox error={error} /> : r ? <StudyRisk r={r} /> : null}
    </div>
  );
}

function StudyRisk({ r }: { r: J }) {
  const [lev, setLev] = useState(1);
  const [riskPerTrade, setRiskPerTrade] = useState(1);
  const daily: J = r.walk_forward?.summary ?? {};
  const trades: number[] = useMemo(() => (r.trade_distribution?.ret_bps ?? []).map((x: number) => x / 1e4), [r]);
  const ts = useMemo(() => tradeStats(trades), [trades]);
  const scaled = useMemo(() => {
    const s = [...trades].map((x) => x * lev).sort((a, b) => a - b);
    return { var95: quantile(s, 0.05), var99: quantile(s, 0.01), es95: s.filter((x) => x <= quantile(s, 0.05)).reduce((a, b) => a + b, 0) / Math.max(1, s.filter((x) => x <= quantile(s, 0.05)).length) };
  }, [trades, lev]);
  // fixed-fractional sizing: risk R% of equity per trade with stop distance = avg loss
  const sizing = useMemo(() => {
    const stop = ts.avgLoss;
    const notionalFrac = stop > 0 ? riskPerTrade / 100 / stop : NaN;
    return { stop, notionalFrac, kellyNotional: ts.kelly };
  }, [ts, riskPerTrade]);
  const mcdd = r.robustness?.mc_trades?.maxdd_quantiles ?? {};
  const ddPlot = useMemo(() => {
    const q = Object.entries(mcdd as Record<string, number>);
    return [{ type: "bar", x: q.map(([k]) => `${(Number(k) * 100).toFixed(0)}%`), y: q.map(([, v]) => v), marker: { color: C.s8 },
      hovertemplate: "Quantil %{x}: Max DD %{y:.1%}<extra></extra>" }];
  }, [mcdd]);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Stat label="VaR 95 % (Tag, WF)" value={pct(daily.var_95, 2)} />
        <Stat label="ES 95 % (Tag, WF)" value={pct(daily.es_95, 2)} />
        <Stat label="VaR 99 % (Tag, WF)" value={pct(daily.var_99, 2)} />
        <Stat label="ES 99 % (Tag, WF)" value={pct(daily.es_99, 2)} />
        <Stat label="Max DD (WF)" value={pct(daily.max_drawdown)} />
        <Stat label="längster DD (Tage)" value={int(daily.max_dd_duration_days)} />
        <Stat label="Risk of Ruin (MC, −50 %)" value={pct(r.robustness?.mc_trades?.risk_of_ruin, 2)} hint="10.000 Trade-Resamplings" />
        <Stat label="max. Verlustserie (Dev)" value={int(r.dev?.summary?.max_consec_losses)} />
      </div>
      <Card title="Positionsgröße & Hebel (interaktiv, auf Basis der echten Dev-Trades)"
        right={<div className="flex flex-wrap gap-3"><NumberInput label="Hebel" value={lev} onChange={setLev} step={0.25} min={0.25} /><NumberInput label="Risiko/Trade %" value={riskPerTrade} onChange={setRiskPerTrade} step={0.25} min={0.1} /></div>}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <Stat label="Trade-VaR 95 % × Hebel" value={pct(scaled.var95, 2)} />
          <Stat label="Trade-VaR 99 % × Hebel" value={pct(scaled.var99, 2)} />
          <Stat label="Trade-ES 95 % × Hebel" value={pct(scaled.es95, 2)} />
          <Stat label="Ø Verlust (Stop-Proxy)" value={`${num(sizing.stop * 1e4)} bp`} />
          <Stat label="Notional/Equity bei Risiko/Trade" value={num(sizing.notionalFrac, 2)} hint="fixed fractional" />
          <Stat label="Kelly-Hebel (μ/σ²)" value={num(sizing.kellyNotional, 2)} hint={ts.mean <= 0 ? "EV ≤ 0 → kein Einsatz" : "½-Kelly empfohlen"} tone={ts.mean > 0 ? "neutral" : "bad"} />
        </div>
        <p className="mt-2 text-[11px] text-ink2">Kelly-Hebel = Ø Trade-Rendite / Varianz der Trade-Renditen (kontinuierliche Näherung). Bei nicht signifikantem Edge ist der Kelly-Schätzer extrem unsicher.</p>
      </Card>
      <Card title="Verteilung des maximalen Drawdowns (Monte Carlo, 10.000 Trade-Resamplings)">
        <Plot data={ddPlot as never} height={240} layout={{ yaxis: { tickformat: ".0%" } }} />
      </Card>
    </div>
  );
}
