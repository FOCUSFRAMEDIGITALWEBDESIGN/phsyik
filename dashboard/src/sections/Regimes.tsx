import { useMemo, useState } from "react";
import Plot, { DIVERGING, SERIES } from "../components/Plot";
import SymbolSelect from "../components/SymbolSelect";
import { Card, DataTable, ErrorBox, Loading, Note, Select, Stat } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct, pval } from "../lib/format";
import type { J, Sym } from "../lib/types";

const DIMS = ["trend", "vol", "shock", "hmm"] as const;

export default function Regimes() {
  const [sym, setSym] = useState<Sym>("XAUUSD");
  const an = useApi<J>(`/api/analytics/${sym}`);
  const reg = useApi<J>("/api/regimes");
  const [dim, setDim] = useState<(typeof DIMS)[number]>("trend");
  const d = an.data;
  const series = useMemo(() => {
    if (!d) return null;
    const src = dim === "hmm" ? d.regimes_hmm?.series : d.regime_series;
    const vals = (dim === "hmm" ? src?.state : src?.[dim]) as (string | number)[] | undefined;
    if (!src || !vals) return null;
    const cats = [...new Set(vals.map(String))].filter((c) => c !== "na").sort();
    return cats.map((cat, i) => {
      const idx = vals.map((v, j) => (String(v) === cat ? j : -1)).filter((j) => j >= 0);
      return { type: "scatter", mode: "markers", name: `${dim}=${cat}`, x: idx.map((j) => src.t[j]), y: idx.map(() => cat),
        marker: { color: SERIES[i % SERIES.length], size: 6, symbol: "line-ns-open", line: { width: 2, color: SERIES[i % SERIES.length] } },
        hovertemplate: `%{x}<br>${dim}=${cat}<extra></extra>` };
    });
  }, [d, dim]);
  const hmmT = useMemo(() => {
    const t = d?.regimes_hmm?.transmat;
    if (!t) return null;
    const labels = t.map((_: unknown, i: number) => `S${i}`);
    return [{ type: "heatmap", x: labels, y: labels, z: t, colorscale: [[0, "#0e3d7e"], [1, "#9dc8f7"]], zmin: 0, zmax: 1, xgap: 2, ygap: 2,
      hovertemplate: "von %{y} nach %{x}: %{z:.3f}<extra></extra>" }];
  }, [d]);
  const cells: J[] = useMemo(() => reg.data?.cells ?? [], [reg.data]);
  const grid = useMemo(() => {
    const c = cells.filter((x) => x.dimension === dim);
    if (!c.length) return null;
    const rows = [...new Set(c.map((x) => `${x.study} · ${x.instrument}`))];
    const cols = [...new Set(c.map((x) => x.regime))].sort();
    const z = rows.map((r) => cols.map((col) => c.find((x) => `${x.study} · ${x.instrument}` === r && x.regime === col)?.sharpe ?? null));
    const p = rows.map((r) => cols.map((col) => c.find((x) => `${x.study} · ${x.instrument}` === r && x.regime === col)?.p_mean_zero_bh ?? null));
    const flat = z.flat().filter((v): v is number => typeof v === "number");
    const m = Math.max(...flat.map(Math.abs), 1e-9);
    return { rows, data: [{ type: "heatmap", x: cols, y: rows, z, customdata: p, colorscale: DIVERGING, zmin: -m, zmax: m, xgap: 2, ygap: 2,
      hovertemplate: "%{y}<br>Regime %{x}<br>Sharpe %{z:.2f}<br>p(μ=0, BH) %{customdata:.4f}<extra></extra>" }] };
  }, [cells, dim]);
  return (
    <div className="space-y-4">
      <Note>
        Regel-basierte Regime: Trend (Efficiency Ratio &gt; 0,25 plus Steigung → auf/ab, sonst seitwärts), Volatilität (Terzile
        des realisierten Vol.-Perzentils) und Schock (abnormale Tagesbewegung). Dazu ein Gauß-HMM mit mehreren Neustarts, kausal
        gefiltert. Alle Regime sind um einen Tag verzögert, damit keine Information aus der Zukunft einfließt.
      </Note>
      <div className="flex flex-wrap gap-3"><SymbolSelect value={sym} onChange={setSym} /><Select label="Dimension" value={dim} options={DIMS} onChange={setDim} /></div>
      {an.loading && !d ? <Loading /> : an.error ? <ErrorBox error={an.error} /> : d && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            {Object.entries((d.regimes_rule?.trend_share ?? {}) as Record<string, number>).map(([k, v]) => <Stat key={k} label={`Trend: ${k}`} value={pct(v)} />)}
            {Object.entries((d.regimes_rule?.vol_share ?? {}) as Record<string, number>).map(([k, v]) => <Stat key={k} label={`Vol: ${k}`} value={pct(v)} />)}
          </div>
          {series && <Card title={`Regime-Zeitreihe ${sym} (Dimension: ${dim})`} subtitle="Shock-Regime nur als Zellen der Strategieauswertung verfügbar"><Plot data={series as never} height={220} layout={{ yaxis: { type: "category" } }} /></Card>}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="HMM-Übergangsmatrix">{hmmT ? <Plot data={hmmT as never} height={260} layout={{ yaxis: { autorange: "reversed" } }} /> : <Note>kein HMM</Note>}</Card>
            <Card title="HMM-Zustände: Rendite am nächsten Tag">
              <DataTable rows={d.regimes_hmm?.state_next_day_return ?? []} cols={[
                { key: "s", label: "Zustand" },
                { key: "mean", label: "E[R nächster Tag]", align: "right", render: (x) => `${num(x.mean * 1e4)} bp` },
                { key: "std", label: "σ", align: "right", render: (x) => pct(x.std, 2) },
                { key: "count", label: "n", align: "right", render: (x) => int(x.count) },
              ]} />
              <p className="mt-2 text-[11px] text-ink2">Zustandsmittel (rv20, ret5): {JSON.stringify(d.regimes_hmm?.means)}</p>
            </Card>
          </div>
        </>
      )}
      <Card title="Welche Strategie funktioniert in welchem Regime?" subtitle="Annualisierte Sharpe der gewählten Konfiguration je Regime (nur Entwicklungsdaten). Hover zeigt den BH-korrigierten p-Wert.">
        {reg.loading && !reg.data ? <Loading /> : reg.error ? <ErrorBox error={reg.error} /> : grid ? (
          <Plot data={grid.data as never} height={Math.max(260, grid.rows.length * 22 + 80)} layout={{ margin: { l: 240, r: 16, t: 20, b: 40 }, xaxis: { type: "category" } }} />
        ) : <Note>Keine Zellen für diese Dimension.</Note>}
        {reg.data && (
          <>
            <h4 className="mb-1 mt-3 text-xs font-semibold text-ink">Signifikant positive Zellen (BH, p &lt; 0,05)</h4>
            {(reg.data.significant_positive_cells ?? []).length ? (
              <DataTable rows={reg.data.significant_positive_cells} cols={[
                { key: "study", label: "Studie" }, { key: "instrument", label: "Markt" }, { key: "dimension", label: "Dimension" }, { key: "regime", label: "Regime" },
                { key: "n_days", label: "Tage", align: "right", render: (x) => int(x.n_days) }, { key: "sharpe", label: "Sharpe", align: "right", render: (x) => num(x.sharpe) },
                { key: "mean_bps", label: "Ø bp/Tag", align: "right", render: (x) => num(x.mean_bps) }, { key: "p_mean_zero_bh", label: "p (BH)", align: "right", render: (x) => pval(x.p_mean_zero_bh) },
              ]} />
            ) : <p className="text-xs text-ink2">Keine. Nach der Mehrfachtest-Korrektur gibt es keine Strategie-Regime-Kombination mit signifikant positiver Rendite.</p>}
            <p className="mt-2 text-[11px] text-ink2">{reg.data.note}</p>
          </>
        )}
      </Card>
    </div>
  );
}
