import { useMemo, useState } from "react";
import Plot, { C, SERIES } from "../components/Plot";
import SymbolSelect from "../components/SymbolSelect";
import Tabs from "../components/Tabs";
import { Card, DataTable, ErrorBox, Loading, Note, Select, Stat, Verdict } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct, pval } from "../lib/format";
import type { J, Sym } from "../lib/types";

const TABS = [
  { id: "scanner", label: "Bedingungs-Scanner" },
  { id: "hyp", label: "Hypothesen-Engine" },
  { id: "ml", label: "Machine Learning" },
  { id: "diag", label: "Statistische Diagnostik" },
] as const;
type Tab = (typeof TABS)[number]["id"];

export default function AlphaResearch() {
  const [tab, setTab] = useState<Tab>("scanner");
  const [sym, setSym] = useState<Sym>("XAUUSD");
  return (
    <div>
      <div className="mb-3"><SymbolSelect value={sym} onChange={setSym} /></div>
      <Tabs tabs={TABS} value={tab} onChange={setTab} />
      {tab === "scanner" && <Scanner sym={sym} />}
      {tab === "hyp" && <Hypotheses sym={sym} />}
      {tab === "ml" && <ML sym={sym} />}
      {tab === "diag" && <Diagnostics sym={sym} />}
    </div>
  );
}

function Scanner({ sym }: { sym: Sym }) {
  const [validated, setValidated] = useState(false);
  const [h, setH] = useState<number | "alle">("alle");
  const q = `/api/scanner/${sym}?limit=400${validated ? "&validated_only=true" : ""}${h !== "alle" ? `&horizon=${h}` : ""}`;
  const { data, error, loading } = useApi<J>(q);
  const rows: J[] = data?.rows ?? [];
  const sm = data?.summary;
  const scatter = useMemo(() => {
    if (!rows.length) return [];
    return [{
      type: "scatter", mode: "markers", name: "Bedingung",
      x: rows.map((r) => r.ev_disc * 1e4), y: rows.map((r) => r.ev_val * 1e4),
      text: rows.map((r) => `${r.features}=${r.levels} · ${r.horizon}m · ${r.direction > 0 ? "long" : "short"}`),
      marker: { size: 8, color: rows.map((r) => (r.validated ? C.s3 : C.s1)), line: { color: C.surface, width: 1 } },
      hovertemplate: "%{text}<br>EV Discovery %{x:.2f} bp<br>EV Validierung %{y:.2f} bp<extra></extra>",
    }];
  }, [rows]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  return (
    <div className="space-y-4">
      {sm && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <Stat label="Tests (Bedingung × Horizont)" value={int(sm.n_tests)} />
          <Stat label="BH-signifikant (Discovery)" value={int(sm.n_bh_significant_disc)} />
          <Stat label="Out-of-sample validiert" value={int(sm.n_validated)} tone={sm.n_validated > 0 ? "good" : "bad"} />
          <Stat label="Round-Trip-Kosten" value={`${num((sm.round_trip_cost ?? 0) * 1e4, 2)} bp`} />
          <Stat label="Discovery bis" value={String(sm.split_day ?? "–")} hint={`Dev-Ende ${sm.dev_end}`} />
          <Stat label="Stichproben" value={int(sm.n_samples)} hint={`alle ${sm.sample_every} min`} />
        </div>
      )}
      <Note>
        Für jede Bedingung C (Tageszeit, Wochentag, Monat, Session, Momentum, Geschwindigkeit, Beschleunigung, Trendstärke,
        Volatilitäts-Perzentil, Range/ATR, Cross-Asset-Momentum, Gap, Volumen und News-Schock sowie Paare davon) und jeden
        Horizont (1–120 min) werden P(R&gt;0|C), E[R|C], die Streuung, EV nach Round-Trip-Kosten, ein Day-Cluster-robuster
        t-Test und die Benjamini-Hochberg-Korrektur berechnet. „Validiert“ heißt: In der Discovery-Stichprobe BH-signifikant,
        in der zeitlich späteren Validierungsstichprobe gleiches Vorzeichen mit p &lt; 0,05 und EV &gt; 0 in beiden Stichproben.
      </Note>
      <Card title="EV nach Kosten: Discovery vs. Validierung" subtitle="Punkte auf der Diagonale replizieren sich, Punkte nahe 0 auf der y-Achse sind Discovery-Artefakte. Grün = validiert.">
        <Plot data={scatter as never} height={340} layout={{ xaxis: { title: { text: "EV Discovery (bp)" } }, yaxis: { title: { text: "EV Validierung (bp)" } },
          shapes: [{ type: "line", x0: -20, x1: 20, y0: -20, y1: 20, line: { color: C.axis, dash: "dot", width: 1 } }] }} />
      </Card>
      <Card title="Bedingungen (nach Discovery-p-Wert sortiert)" right={
        <div className="flex gap-3">
          <label className="flex items-center gap-1 text-xs text-ink2"><input type="checkbox" checked={validated} onChange={(e) => setValidated(e.target.checked)} /> nur validierte</label>
          <Select label="Horizont" value={h} options={["alle", 1, 5, 15, 30, 60, 120] as const} onChange={setH} format={(v) => (v === "alle" ? "alle" : `${v} min`)} />
        </div>}>
        <DataTable rows={rows} cols={[
          { key: "features", label: "Merkmale" }, { key: "levels", label: "Ausprägung" },
          { key: "horizon", label: "H (min)", align: "right" },
          { key: "direction", label: "Richtung", render: (r) => (r.direction > 0 ? "long" : "short") },
          { key: "n_disc", label: "n", align: "right", render: (r) => int(r.n_disc) },
          { key: "p_up_disc", label: "P(R>0|C)", align: "right", render: (r) => pct(r.p_up_disc) },
          { key: "mean_disc", label: "E[R|C] bp", align: "right", render: (r) => num(r.mean_disc * 1e4) },
          { key: "std_disc", label: "σ bp", align: "right", render: (r) => num((r.std_disc ?? NaN) * 1e4, 1) },
          { key: "ev_disc", label: "EV netto bp", align: "right", render: (r) => num(r.ev_disc * 1e4) },
          { key: "ci_lo_disc", label: "95%-KI bp", align: "right", render: (r) => (r.ci_lo_disc !== undefined ? `[${num(r.ci_lo_disc * 1e4, 1)}, ${num(r.ci_hi_disc * 1e4, 1)}]` : "–") },
          { key: "p_disc", label: "p", align: "right", render: (r) => pval(r.p_disc) },
          { key: "p_adj_bh", label: "p (BH)", align: "right", render: (r) => pval(r.p_adj_bh) },
          { key: "mean_val", label: "E[R] Val. bp", align: "right", render: (r) => num(r.mean_val * 1e4) },
          { key: "p_val", label: "p Val.", align: "right", render: (r) => pval(r.p_val) },
          { key: "validated", label: "validiert", render: (r) => (r.validated ? <span className="text-good">✓</span> : <span className="text-ink2">–</span>) },
        ]} />
      </Card>
    </div>
  );
}

function Hypotheses({ sym }: { sym: Sym }) {
  const { data, error, loading } = useApi<J>(`/api/hypotheses/${sym}`);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const hyps: J[] = data.hypotheses ?? [];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="gescannte Tests" value={int(data.n_tests_scanned)} />
        <Stat label="validierte Bedingungen" value={int(data.n_validated)} />
        <Stat label="als Strategie getestet" value={int(data.n_tested_as_strategy)} />
        <Stat label="Holdout" value={data.holdout?.evaluated ? `ausgewertet (ab ${data.holdout.boundary})` : data.holdout?.refused ? "verweigert (Register)" : "nicht ausgewertet"}
          tone={data.holdout?.contaminated ? "bad" : undefined} hint={data.holdout?.contaminated ? "⚠ kontaminiert" : undefined} />
      </div>
      {data.holdout?.contaminated && (
        <div className="rounded-md border border-warn/50 bg-warn/10 p-3 text-xs"><b className="text-warn">⚠ Holdout nicht sauber:</b> {data.holdout.note}</div>
      )}
      {data.contamination_diagnostic && (
        <Card title="Kontaminations-Diagnose des Holdouts" subtitle="Dieselbe eingefrorene Regel, Holdout getrennt nach bereits gesehenem und nie verwendetem Zeitraum.">
          <DataTable rows={Object.entries(data.contamination_diagnostic.segments as Record<string, J>).flatMap(([seg, v]) =>
            Object.entries(v as Record<string, J>).map(([c, m]) => ({ seg, c, ...m })))} cols={[
            { key: "seg", label: "Abschnitt" }, { key: "c", label: "Kosten" },
            { key: "start", label: "von" }, { key: "end", label: "bis" },
            { key: "sharpe", label: "Sharpe", align: "right", render: (r) => num(r.sharpe) },
            { key: "total_return", label: "Rendite", align: "right", render: (r) => pct(r.total_return) },
            { key: "profit_factor", label: "PF", align: "right", render: (r) => num(r.profit_factor) },
            { key: "n_trades", label: "Trades", align: "right", render: (r) => int(r.n_trades) },
          ]} />
        </Card>
      )}
      <Note>
        Die Engine formuliert aus den stärksten Scanner-Bedingungen automatisch Handelsregeln (Einstieg bei erfüllter Bedingung,
        Zeitausstieg nach h Minuten) und testet sie mit dem ereignisbasierten Backtester inkl. Kosten. Die Deflated Sharpe Ratio
        verwendet als Anzahl der Versuche <b>alle</b> gescannten Tests. Der Holdout wird pro Markt genau einmal für die eingefrorene Menge ausgewertet.
      </Note>
      {hyps.length ? (
        <Card title="Getestete Hypothesen">
          <DataTable rows={hyps} cols={[
            { key: "hypothesis", label: "Hypothese" },
            { key: "verdict", label: "Urteil", render: (r) => <Verdict v={r.verdict} /> },
            { key: "s", label: "Dev Sharpe", align: "right", value: (r) => r.dev_backtest?.sharpe, render: (r) => num(r.dev_backtest?.sharpe) },
            { key: "pf", label: "Dev PF", align: "right", value: (r) => r.dev_backtest?.profit_factor, render: (r) => num(r.dev_backtest?.profit_factor) },
            { key: "wr", label: "Dev Win", align: "right", value: (r) => r.dev_backtest?.win_rate, render: (r) => pct(r.dev_backtest?.win_rate) },
            { key: "n", label: "Dev Trades", align: "right", value: (r) => r.dev_backtest?.n_trades, render: (r) => int(r.dev_backtest?.n_trades) },
            { key: "c2", label: "Sharpe @2×Kosten", align: "right", value: (r) => r.dev_costs_x2_sharpe, render: (r) => num(r.dev_costs_x2_sharpe) },
            { key: "dsr", label: "DSR", align: "right", value: (r) => r.dsr_all_tests, render: (r) => num(r.dsr_all_tests, 3) },
            { key: "hs", label: "Holdout Sharpe", align: "right", value: (r) => r.holdout?.sharpe, render: (r) => num(r.holdout?.sharpe) },
            { key: "ht", label: "Holdout Trades", align: "right", value: (r) => r.holdout?.n_trades, render: (r) => int(r.holdout?.n_trades) },
          ]} />
        </Card>
      ) : <Note>Keine validierte Bedingung → keine Hypothese wurde als Strategie getestet. Ein solches Ergebnis ist ein gültiges (negatives) Forschungsergebnis.</Note>}
    </div>
  );
}

function ML({ sym }: { sym: Sym }) {
  const { data, error, loading } = useApi<J[]>("/api/ml");
  const rep = data?.find((d) => d.symbol === sym);
  const bars = useMemo(() => {
    if (!rep) return [];
    const m = Object.entries(rep.models as Record<string, J>);
    return [
      { type: "bar", name: "Log-Loss-Verbesserung ggü. Basisrate (×1000)", x: m.map(([k]) => k),
        y: m.map(([, v]) => (rep.models.base_rate.logloss - v.logloss) * 1000), marker: { color: SERIES[0] },
        hovertemplate: "%{x}<br>Δ Log-Loss ×1000: %{y:.3f}<extra></extra>" },
    ];
  }, [rep]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!rep) return <ErrorBox error={`Kein ML-Ergebnis für ${sym} (python -m quant_engine ml ${sym}).`} />;
  const models = Object.entries(rep.models as Record<string, J>).map(([k, v]) => ({ model: k, ...v }));
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Horizont" value={`${rep.horizon_min} min`} hint={`Raster ${rep.grid_min} min`} />
        <Stat label="OOS-Prognosen" value={int(rep.n_oos_predictions)} hint={`Jahre ${rep.oos_years?.[0]}–${rep.oos_years?.at(-1)}`} />
        <Stat label="bestes Modell (Log-Loss)" value={rep.best_by_logloss} />
        <Stat label="Mehrwert ggü. Benchmark" value={rep.any_model_adds_value ? "✓ ja" : "✕ nein"} tone={rep.any_model_adds_value ? "good" : "bad"} />
        <Stat label="Quantil-Coverage 10–90" value={pct(rep.quantile_model?.coverage_10_90)} hint="Soll 80 %" />
        <Stat label="IC (q50 vs. Rendite)" value={num(rep.quantile_model?.spearman_ic_q50, 3)} />
      </div>
      <Note>
        Expandierendes Walk-Forward nach Jahren mit Purging und Embargo (Label-Horizont), nur auf den Entwicklungsdaten.
        Benchmarks sind die Basisrate und eine Logit-Regression nur auf Momentum. Ein komplexes Modell gilt nur dann als Mehrwert,
        wenn der Diebold-Mariano-Test einen signifikant kleineren Log-Loss als die Basisrate zeigt und die Netto-Sharpe der
        daraus abgeleiteten Signale positiv ist. {rep.lstm_error ? `LSTM: ${rep.lstm_error}` : ""}
      </Note>
      <Card title="Out-of-sample Log-Loss-Verbesserung ggü. Basisrate" subtitle="Positiv = besser als die unbedingte Wahrscheinlichkeit">
        <Plot data={bars as never} height={260} />
      </Card>
      <Card title="Modellvergleich (out-of-sample)">
        <DataTable rows={models} cols={[
          { key: "model", label: "Modell" },
          { key: "logloss", label: "Log-Loss", align: "right", render: (r) => num(r.logloss, 5) },
          { key: "brier", label: "Brier", align: "right", render: (r) => num(r.brier, 5) },
          { key: "auc", label: "AUC", align: "right", render: (r) => num(r.auc, 4) },
          { key: "accuracy", label: "Trefferquote", align: "right", render: (r) => pct(r.accuracy, 2) },
          { key: "dm", label: "DM-Stat", align: "right", value: (r) => r.dm_vs_base?.stat, render: (r) => num(r.dm_vs_base?.stat) },
          { key: "dmp", label: "DM p", align: "right", value: (r) => r.dm_vs_base?.p_value, render: (r) => pval(r.dm_vs_base?.p_value) },
          { key: "tn", label: "Trades (m=2 %)", align: "right", value: (r) => r.trade_m2?.n_trades, render: (r) => int(r.trade_m2?.n_trades) },
          { key: "tb", label: "Ø netto bp", align: "right", value: (r) => r.trade_m2?.mean_net_bps, render: (r) => num(r.trade_m2?.mean_net_bps) },
          { key: "ts", label: "Netto-Sharpe", align: "right", value: (r) => r.trade_m2?.daily_sharpe_ann, render: (r) => num(r.trade_m2?.daily_sharpe_ann) },
          { key: "av", label: "Mehrwert", render: (r) => (r.model === "base_rate" ? "Benchmark" : rep.adds_value_vs_base?.[r.model] ? <span className="text-good">✓</span> : <span className="text-crit">✕</span>) },
        ]} />
      </Card>
    </div>
  );
}

function Diagnostics({ sym }: { sym: Sym }) {
  const { data: d, error, loading } = useApi<J>(`/api/analytics/${sym}`);
  const garch = useMemo(() => d?.garch_cond_vol ? [{ type: "scatter", mode: "lines", name: "bedingte Vol. (ann.)", x: d.garch_cond_vol.t, y: d.garch_cond_vol.v, line: { color: C.s1, width: 1.5 } }] : [], [d]);
  if (loading && !d) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!d) return null;
  const vm = d.volatility_models?.models ?? {};
  return (
    <div className="space-y-4">
      <Note>Alle Diagnosen beziehen sich ausschließlich auf die Entwicklungsdaten (bis {d.dev_end}, {int(d.n_days)} Handelstage). Tagesrenditen, wenn nicht anders angegeben.</Note>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="ann. Rendite / Vol." value={`${pct(d.returns?.ann_mean)} / ${pct(d.returns?.ann_vol)}`} />
        <Stat label="Schiefe / Exzess-Kurtosis" value={`${num(d.returns?.skew)} / ${num(d.returns?.excess_kurtosis, 1)}`} hint={`Jarque-Bera p=${pval(d.returns?.jb_p)}`} />
        <Stat label="Hurst (täglich)" value={num(d.hurst_daily, 3)} hint="0,5 = Random Walk" />
        <Stat label="Bayes P(μ>0)" value={pct(d.bayes_daily_mean?.p_gt_0)} hint={`BF₁₀ = ${num(d.bayes_factor_mean, 3)}`} />
        <Stat label="Mutual Info lag 1" value={num(d.mi_lag1?.mi, 4)} hint={`Permutations-p=${num(d.mi_lag1?.p, 3)}`} />
        <Stat label="Fourier (Fisher g)" value={`p=${num(d.fourier_returns?.fisher_p, 3)}`} hint="Periodizität signifikant?" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Stationarität & Abhängigkeit">
          <table className="w-full text-xs tabular"><tbody>
            <tr className="border-b border-line/60"><td>ADF / KPSS Renditen</td><td className="text-right">p={pval(d.stationarity_returns?.adf_p)} / p={pval(d.stationarity_returns?.kpss_p)}</td><td className="pl-2">{d.stationarity_returns?.stationary ? "stationär" : "nicht stationär"}</td></tr>
            <tr className="border-b border-line/60"><td>ADF / KPSS log-Preis</td><td className="text-right">p={pval(d.stationarity_logprice?.adf_p)} / p={pval(d.stationarity_logprice?.kpss_p)}</td><td className="pl-2">{d.stationarity_logprice?.stationary ? "stationär" : "nicht stationär"}</td></tr>
            {Object.entries((d.ljung_box_returns ?? {}) as Record<string, J>).map(([lag, v]) => (
              <tr key={lag} className="border-b border-line/60"><td>Ljung-Box Renditen, lag {lag}</td><td className="text-right">p={pval(v.p)}</td><td /></tr>
            ))}
            {Object.entries((d.ljung_box_sq_returns ?? {}) as Record<string, J>).map(([lag, v]) => (
              <tr key={lag} className="border-b border-line/60"><td>Ljung-Box quadr. Renditen, lag {lag}</td><td className="text-right">p={pval(v.p)}</td><td className="pl-2">{v.p < 0.05 ? "Vol.-Clustering" : ""}</td></tr>
            ))}
            {(d.variance_ratios ?? []).map((v: J) => (
              <tr key={v.q} className="border-b border-line/60"><td>Varianz-Ratio q={v.q}</td><td className="text-right">VR={num(v.vr, 3)}, z={num(v.z)}</td><td className="pl-2">p={pval(v.p)}</td></tr>
            ))}
          </tbody></table>
        </Card>
        <Card title="Volatilitätsmodelle (Student-t)" subtitle={`bestes Modell nach AIC: ${d.volatility_models?.best_by_aic ?? "–"}`}>
          <DataTable rows={Object.entries(vm as Record<string, J>).map(([k, v]) => ({ model: k, ...v }))} cols={[
            { key: "model", label: "Modell" }, { key: "aic", label: "AIC", align: "right", render: (r) => num(r.aic, 1) },
            { key: "bic", label: "BIC", align: "right", render: (r) => num(r.bic, 1) },
            { key: "persistence", label: "Persistenz", align: "right", render: (r) => num(r.persistence, 4) },
            { key: "params", label: "Parameter", render: (r) => <code className="text-[10px]">{Object.entries(r.params ?? {}).map(([k, v]) => `${k}=${num(v, 4)}`).join(" ")}</code> },
          ]} />
        </Card>
      </div>
      {garch.length > 0 && <Card title="Bedingte Volatilität (bestes Modell)"><Plot data={garch as never} height={240} /></Card>}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Extremwerttheorie (POT/GPD)">
          <table className="w-full text-xs tabular"><thead><tr className="text-ink2"><th /><th className="text-right">linkes Ende</th><th className="text-right">rechtes Ende</th></tr></thead><tbody>
            {["xi", "hill_xi", "var_0.99", "es_0.99", "var_0.999", "es_0.999", "n_exceed"].map((k) => (
              <tr key={k} className="border-t border-line/60"><td>{k}</td><td className="text-right">{k.startsWith("var") || k.startsWith("es") ? pct(d.evt_left?.[k], 2) : num(d.evt_left?.[k], 3)}</td><td className="text-right">{k.startsWith("var") || k.startsWith("es") ? pct(d.evt_right?.[k], 2) : num(d.evt_right?.[k], 3)}</td></tr>
            ))}
          </tbody></table>
        </Card>
        <Card title="Ornstein-Uhlenbeck (log-Preis)">
          <table className="w-full text-xs tabular"><tbody>
            <tr><td>θ (Mean-Reversion-Rate/Tag)</td><td className="text-right">{num(d.ou_logprice?.theta, 5)}</td></tr>
            <tr><td>Halbwertszeit (Tage)</td><td className="text-right">{num(d.ou_logprice?.half_life, 1)}</td></tr>
            <tr><td>t(b−1) (≈ ADF)</td><td className="text-right">{num(d.ou_logprice?.t_b_minus_1)}</td></tr>
          </tbody></table>
          <p className="mt-2 text-[11px] text-ink2">Ein OU-Fit auf einen nicht-stationären Preis ist nur deskriptiv. Die Halbwertszeit ist nur interpretierbar, wenn ADF die Einheitswurzel verwirft.</p>
        </Card>
        <Card title="Strukturbrüche (PELT, Volatilität)">
          <p className="text-xs text-ink2">{int(d.change_points_vol?.n)} Bruchpunkte:</p>
          <ul className="mt-1 text-xs tabular">{(d.change_points_vol?.breakpoints ?? []).map((b: string) => <li key={b}>{b.slice(0, 10)}</li>)}</ul>
        </Card>
      </div>
      <Card title="Markov-Kette (Renditeterzile) & nächster Tag">
        <DataTable rows={d.markov_chain?.conditional ?? []} cols={[
          { key: "state", label: "Zustand heute (0=unteres Terzil)" },
          { key: "mean_next", label: "E[R morgen]", align: "right", render: (r) => `${num(r.mean_next * 1e4, 2)} bp` },
          { key: "p_up_next", label: "P(R morgen > 0)", align: "right", render: (r) => pct(r.p_up_next) },
          { key: "n", label: "n", align: "right", render: (r) => int(r.n) },
        ]} />
        {d.markov_chain?.p_independence !== undefined && <p className="mt-2 text-xs text-ink2">χ²-Unabhängigkeitstest p = {pval(d.markov_chain.p_independence)}</p>}
      </Card>
    </div>
  );
}
