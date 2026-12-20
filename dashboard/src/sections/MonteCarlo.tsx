import { useMemo, useState } from "react";
import Plot, { C } from "../components/Plot";
import StudyPicker from "../components/StudyPicker";
import { Button, Card, ErrorBox, Loading, Note, NumberInput, Stat } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct } from "../lib/format";
import { monteCarlo, type MCResult } from "../lib/stats";
import type { J } from "../lib/types";

export default function MonteCarlo() {
  const [file, setFile] = useState<string | null>(null);
  const { data: r, error, loading } = useApi<J>(file ? `/api/studies/${file}` : null);
  return (
    <div className="space-y-4">
      <StudyPicker value={file} onChange={setFile} />
      {loading && !r ? <Loading /> : error ? <ErrorBox error={error} /> : r ? <MC r={r} key={r.study + r.instrument} /> : null}
    </div>
  );
}

function MC({ r }: { r: J }) {
  const mc = r.robustness?.mc_trades;
  const bb = r.robustness?.mc_block_bootstrap;
  const useEquity = Array.isArray(r.trade_distribution?.ret_equity_bps);
  const trades: number[] = useMemo(() => ((useEquity ? r.trade_distribution.ret_equity_bps : r.trade_distribution?.ret_bps) ?? []).map((x: number) => x / 1e4), [r, useEquity]);
  const [sims, setSims] = useState(2000);
  const [n, setN] = useState(Math.min(1000, mc?.n_trades ?? 500));
  const [lev, setLev] = useState(1);
  const [extra, setExtra] = useState(0);
  const [ruin, setRuin] = useState(50);
  const [seed, setSeed] = useState(1);
  const [res, setRes] = useState<MCResult | null>(null);
  const run = () => setRes(monteCarlo(trades, { sims, trades: n, leverage: lev, extraCost: extra / 1e4, ruin: ruin / 100, seed }));
  const fan = useMemo(() => {
    if (!res) return [];
    const x = res.qPaths[0].v.map((_, i) => Math.round((i / (res.qPaths[0].v.length - 1)) * n));
    const get = (q: number) => res.qPaths.find((p) => p.q === q)!.v;
    return [
      { type: "scatter", mode: "lines", x, y: get(0.95), line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
      { type: "scatter", mode: "lines", x, y: get(0.05), fill: "tonexty", fillcolor: "rgba(51,140,237,0.15)", line: { width: 0 }, name: "5–95 %" },
      { type: "scatter", mode: "lines", x, y: get(0.75), line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
      { type: "scatter", mode: "lines", x, y: get(0.25), fill: "tonexty", fillcolor: "rgba(51,140,237,0.3)", line: { width: 0 }, name: "25–75 %" },
      { type: "scatter", mode: "lines", x, y: get(0.5), line: { color: C.s1, width: 2 }, name: "Median" },
    ];
  }, [res, n]);
  const precomputed = useMemo(() => {
    if (!mc) return [];
    const t: J[] = (mc.sample_paths ?? []).map((p: number[], i: number) => ({ type: "scatter", mode: "lines", y: p, line: { color: "rgba(156,156,156,0.25)", width: 1 }, showlegend: i === 0, name: "Beispielpfade", hoverinfo: "skip" }));
    return t;
  }, [mc]);
  const finalHist = useMemo(() => {
    const h = mc?.hist_final;
    if (!h) return [];
    const mids = h.edges.slice(0, -1).map((e: number, i: number) => (e + h.edges[i + 1]) / 2);
    return [{ type: "bar", x: mids, y: h.counts, marker: { color: mids.map((m: number) => (m >= 1 ? C.s1 : C.s8)) }, hovertemplate: "Endwert %{x:.3f}: %{y}<extra></extra>" }];
  }, [mc]);
  const sharpeHist = useMemo(() => {
    const h = bb?.sharpe_hist;
    if (!h) return [];
    const mids = h.edges.slice(0, -1).map((e: number, i: number) => (e + h.edges[i + 1]) / 2);
    return [{ type: "bar", x: mids, y: h.counts, marker: { color: mids.map((m: number) => (m >= 0 ? C.s1 : C.s8)) }, hovertemplate: "Sharpe %{x:.2f}: %{y}<extra></extra>" }];
  }, [bb]);
  return (
    <div className="space-y-4">
      <Card title="Vorberechnet: 10.000 Simulationen (Dev-Trades der gewählten Konfiguration)">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <Stat label="P(Verlust)" value={pct(mc?.p_loss)} />
          <Stat label="Risk of Ruin" value={pct(mc?.risk_of_ruin, 2)} hint={`Schwelle −${pct(mc?.ruin_threshold, 0)}`} />
          <Stat label="Endwert 5 % / 50 % / 95 %" value={`${num(mc?.final_quantiles?.["0.05"], 2)} / ${num(mc?.final_quantiles?.["0.5"], 2)} / ${num(mc?.final_quantiles?.["0.95"], 2)}`} />
          <Stat label="Max DD Median / 95 %" value={`${pct(mc?.maxdd_quantiles?.["0.5"])} / ${pct(mc?.maxdd_quantiles?.["0.05"])}`} />
          <Stat label="Block-Bootstrap P(Sharpe ≤ 0)" value={pct(bb?.p_sharpe_le_0)} hint={`stationär, Ø Blocklänge ${bb?.block} Tage`} />
          <Stat label="Sharpe 2,5 % … 97,5 %" value={`${num(bb?.sharpe_quantiles?.["0.025"])} … ${num(bb?.sharpe_quantiles?.["0.975"])}`} />
        </div>
        <div className="mt-3 grid gap-4 lg:grid-cols-3">
          <Plot data={precomputed as never} height={240} layout={{ title: { text: "50 Beispielpfade", font: { size: 12, color: C.ink2 } }, xaxis: { title: { text: "Trade #" } } }} />
          <Plot data={finalHist as never} height={240} layout={{ title: { text: "Endwert-Verteilung", font: { size: 12, color: C.ink2 } }, bargap: 0.05 }} />
          <Plot data={sharpeHist as never} height={240} layout={{ title: { text: "Sharpe (Block-Bootstrap der Tagesrenditen)", font: { size: 12, color: C.ink2 } }, bargap: 0.05 }} />
        </div>
      </Card>
      <Card title="Eigene Simulation (läuft im Browser)" subtitle={`Ziehen mit Zurücklegen aus ${int(trades.length)} echten Trade-Renditen ${useEquity ? "(Rendite auf Equity)" : "(Rendite auf Notional × Hebel)"}. Zusatzkosten werden pro Trade abgezogen.`}>
        <div className="flex flex-wrap items-end gap-4">
          <NumberInput label="Simulationen" value={sims} onChange={(v) => setSims(Math.max(100, Math.min(10000, Math.round(v))))} step={500} />
          <NumberInput label="Trades/Pfad" value={n} onChange={(v) => setN(Math.max(10, Math.min(20000, Math.round(v))))} step={100} />
          <NumberInput label="Hebel" value={lev} onChange={setLev} step={0.25} min={0.1} />
          <NumberInput label="Zusatzkosten bp" value={extra} onChange={setExtra} step={0.25} />
          <NumberInput label="Ruin-Schwelle %" value={ruin} onChange={setRuin} step={5} min={5} max={95} />
          <NumberInput label="Seed" value={seed} onChange={setSeed} />
          <Button tone="primary" disabled={!trades.length} onClick={run}>Simulieren</Button>
        </div>
        {!trades.length && <Note>Keine Trade-Stichprobe in dieser Studie.</Note>}
        {res && (
          <>
            <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
              <Stat label="P(Verlust)" value={pct(res.pLoss)} tone={res.pLoss < 0.5 ? "good" : "bad"} />
              <Stat label="P(Ruin)" value={pct(res.pRuin, 2)} />
              <Stat label="Endwert Median" value={num(res.medianFinal, 3)} />
              <Stat label="Endwert 5 % / 95 %" value={`${num(res.p05Final, 3)} / ${num(res.p95Final, 3)}`} />
              <Stat label="Max DD Median" value={pct(res.medianDD)} />
              <Stat label="Max DD 95 %-Quantil" value={pct(res.p95DD)} />
            </div>
            <Plot data={fan as never} height={320} layout={{ xaxis: { title: { text: "Trade #" } }, yaxis: { title: { text: "Equity (Start = 1)" } } }} />
          </>
        )}
      </Card>
    </div>
  );
}
