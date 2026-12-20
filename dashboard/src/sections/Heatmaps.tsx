import { useMemo, useState } from "react";
import Plot, { C, DIVERGING } from "../components/Plot";
import SymbolSelect from "../components/SymbolSelect";
import { Card, ErrorBox, Loading, Note, Select, Stat } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct, pval } from "../lib/format";
import type { J, Sym } from "../lib/types";

const WD = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const HORIZONS = [1, 5, 15, 30, 60, 120] as const;
const METRICS = ["p_up_disc", "mean_disc", "ev_disc", "t_disc"] as const;

function levelLabel(feature: string, v: string) {
  if (feature === "weekday") return WD[Number(v)] ?? v;
  if (feature === "hour") return `${v}h`;
  if (feature === "month") return ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"][Number(v) - 1] ?? v;
  if (["L", "M", "H"].includes(v)) return `${feature}:${v}`;
  return String(v);
}

function symmetric(z: (number | null)[][], center = 0) {
  const flat = z.flat().filter((v): v is number => typeof v === "number");
  const m = Math.max(...flat.map((v) => Math.abs(v - center)), 1e-12);
  return { zmin: center - m, zmax: center + m };
}

export default function Heatmaps() {
  const [sym, setSym] = useState<Sym>("XAUUSD");
  const seas = useApi<J>(`/api/seasonality/${sym}`);
  const [fam, setFam] = useState("hour&weekday");
  const [h, setH] = useState<(typeof HORIZONS)[number]>(60);
  const [metric, setMetric] = useState<(typeof METRICS)[number]>("p_up_disc");
  const hm = useApi<J>(`/api/heatmap/${sym}?features=${encodeURIComponent(fam)}&horizon=${h}&metric=${metric}`);
  const [anchor, setAnchor] = useState<string>("");
  const s = seas.data;

  const hw = useMemo(() => {
    if (!s?.heatmap) return null;
    const z = s.heatmap.p_up_fwd60;
    return [{ type: "heatmap", x: s.heatmap.hours.map((x: number) => `${x}h`), y: s.heatmap.weekdays.map((d: number) => WD[d]), z,
      colorscale: DIVERGING, ...symmetric(z, 0.5), xgap: 2, ygap: 2,
      customdata: s.heatmap.mean_fwd60_bps, text: s.heatmap.n,
      hovertemplate: "%{y} %{x}<br>P(R₆₀>0) = %{z:.3f}<br>E[R₆₀] = %{customdata:.2f} bp<br>n = %{text}<extra></extra>" }];
  }, [s]);
  const prof = useMemo(() => {
    if (!s?.profile) return null;
    const p = s.profile;
    const x = p.minute_of_day.map((m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`);
    const sig = p.p_bh.map((v: number) => v < 0.05);
    return {
      pup: [
        { type: "scatter", mode: "lines", name: "P(R₁>0)", x, y: p.p_up, line: { color: C.s1, width: 1 } },
        { type: "scatter", mode: "markers", name: "BH-signifikant (Mittelwert)", x: x.filter((_: string, i: number) => sig[i]), y: p.p_up.filter((_: number, i: number) => sig[i]), marker: { color: C.s2, size: 8 } },
      ],
      vol: [
        { type: "scatter", mode: "lines", name: "|R| Mittel (bp)", x, y: p.abs_mean_bps, line: { color: C.s3, width: 1 } },
        { type: "scatter", mode: "lines", name: "|R| 90%-Quantil (bp)", x, y: p.abs_q90_bps, line: { color: C.s4, width: 1 } },
      ],
      cont: [{ type: "scatter", mode: "lines", name: "P(Fortsetzung)", x, y: p.p_continuation, line: { color: C.s7, width: 1 } }],
      mfe: [
        { type: "scatter", mode: "lines", name: "Ø MFE 30 min (bp)", x, y: p.mfe_bps, line: { color: C.s1, width: 1 } },
        { type: "scatter", mode: "lines", name: "Ø MAE 30 min (bp)", x, y: p.mae_bps, line: { color: C.s8, width: 1 } },
      ],
    };
  }, [s]);
  const anchors = Object.keys(s?.events ?? {});
  const a = anchors.includes(anchor) ? anchor : anchors[0];
  const ev = s?.events?.[a];
  const evPlot = useMemo(() => ev ? [
    { type: "scatter", mode: "lines", name: "Ø kumulierte Rendite (bp)", x: ev.offsets, y: ev.mean_path_bps, line: { color: C.s1, width: 2 } },
    { type: "scatter", mode: "lines", name: "Median (bp)", x: ev.offsets, y: ev.median_path_bps, line: { color: C.s4, width: 1.5, dash: "dot" } },
  ] : [], [ev]);
  const fam2 = useMemo(() => {
    const d = hm.data;
    if (!d) return null;
    const center = metric === "p_up_disc" ? 0.5 : 0;
    const scale = metric === "mean_disc" || metric === "ev_disc" ? 1e4 : 1;
    const z = d.z.map((row: (number | null)[]) => row.map((v) => (v === null ? null : v * scale)));
    const [fa, fb] = String(d.features).split("&");
    return [{ type: "heatmap", x: d.cols.map((c: string) => levelLabel(fb, c)), y: d.rows.map((r: string) => levelLabel(fa, r)), z, colorscale: DIVERGING, ...symmetric(z, center), xgap: 2, ygap: 2,
      customdata: d.p_bh, hovertemplate: `${d.features}<br>%{y} & %{x}<br>${metric} = %{z:.3f}<br>p(BH) = %{customdata:.4f}<extra></extra>` }];
  }, [hm.data, metric]);
  const famLabels = fam.split("&");
  return (
    <div className="space-y-4">
      <SymbolSelect value={sym} onChange={setSym} />
      {seas.loading && !s ? <Loading /> : seas.error ? <ErrorBox error={seas.error} /> : s && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Zeitzone" value={s.session_tz} />
            <Stat label="Entwicklungsdaten bis" value={s.dev_end} />
            <Stat label="BH-signifikante Minuten" value={int(s.n_minutes_bh_significant)} hint="Mittelwert der 1-min-Rendite ≠ 0" />
            <Stat label="Minuten im Profil" value={int(s.profile?.minute_of_day?.length)} />
          </div>
          <Card title="P(Rendite der nächsten 60 min > 0) nach Wochentag × Stunde (lokale Börsenzeit)" subtitle="Blau > 50 %, Rot < 50 %, Grau ≈ 50 %. Hover zeigt den Erwartungswert und n.">
            {hw && <Plot data={hw as never} height={300} />}
          </Card>
          {prof && (
            <div className="grid gap-4 lg:grid-cols-2">
              <Card title="Minutenprofil: P(R₁ > 0)"><Plot data={prof.pup as never} height={250} layout={{ xaxis: { nticks: 12 } }} /></Card>
              <Card title="Minutenprofil: Volatilität"><Plot data={prof.vol as never} height={250} layout={{ xaxis: { nticks: 12 } }} /></Card>
              <Card title="Minutenprofil: Fortsetzungswahrscheinlichkeit" subtitle="P(Vorzeichen r_t = Vorzeichen r_{t−1}) für 1-min-Renditen; 1 − P = Umkehrwahrscheinlichkeit"><Plot data={prof.cont as never} height={250} layout={{ xaxis: { nticks: 12 } }} /></Card>
              <Card title="Minutenprofil: MFE / MAE (nächste 30 min)"><Plot data={prof.mfe as never} height={250} layout={{ xaxis: { nticks: 12 } }} /></Card>
            </div>
          )}
          {ev && (
            <Card title="Ereignisfenster" subtitle="Kumulierte Rendite von −30 bis +120 min um den Anker (London Open, NY Open, Fixings, Makro-Termine)"
              right={<Select label="Anker" value={a} options={anchors} onChange={setAnchor} />}>
              <Plot data={evPlot as never} height={280} layout={{ xaxis: { title: { text: "Minuten relativ zum Anker" } }, yaxis: { title: { text: "bp" } },
                shapes: [{ type: "line", x0: 0, x1: 0, yref: "paper", y0: 0, y1: 1, line: { color: C.axis, dash: "dot" } }] }} />
              <div className="mt-2 grid grid-cols-2 gap-3 md:grid-cols-4">
                <Stat label="Ereignisse" value={int(ev.n)} />
                <Stat label="P(Fortsetzung) 30 → 60 min" value={pct(ev.persistence_p)} hint={`Binomial-p = ${pval(ev.persistence_binom_p)}`} />
                <Stat label="Ø Rendite +60 min" value={`${num(ev.post60_mean_bps)} bp`} />
                <Stat label="t-Stat +60 min" value={num(ev.post60_t)} />
              </div>
            </Card>
          )}
        </>
      )}
      <Card title="Bedingte Wahrscheinlichkeiten aus dem Scanner (Discovery-Stichprobe)"
        right={<div className="flex flex-wrap gap-3">
          <Select label="Merkmalspaar" value={fam} options={hm.data?.families?.filter((f: string) => f.includes("&")) ?? [fam]} onChange={setFam} />
          <Select label="Horizont" value={h} options={HORIZONS} onChange={setH} format={(v) => `${v} min`} />
          <Select label="Kennzahl" value={metric} options={METRICS} onChange={setMetric} />
        </div>}>
        {hm.loading && !hm.data ? <Loading /> : hm.error ? <ErrorBox error={hm.error} /> : fam2 && (
          <Plot data={fam2 as never} height={340} layout={{ xaxis: { title: { text: famLabels[1] }, type: "category" }, yaxis: { title: { text: famLabels[0] }, type: "category" } }} />
        )}
        <Note>L/M/H = unteres, mittleres, oberes Terzil (Schwellen nur aus der Discovery-Stichprobe). Mittelwert und EV in bp. Signifikanz nach Benjamini-Hochberg über alle Tests des Markts.</Note>
      </Card>
    </div>
  );
}
