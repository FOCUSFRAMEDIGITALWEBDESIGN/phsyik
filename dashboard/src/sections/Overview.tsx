import { useMemo } from "react";
import Plot, { C } from "../components/Plot";
import { Card, DataTable, ErrorBox, Loading, Note, Stat, Verdict, type Col } from "../components/ui";
import { useApi } from "../lib/api";
import { eur, int, num, pct } from "../lib/format";
import type { J, StudyRow } from "../lib/types";

export default function Overview() {
  const { data, error, loading } = useApi<J>("/api/overview");
  const rows: StudyRow[] = useMemo(() => data?.studies ?? [], [data]);
  const chart = useMemo(() => {
    const r = [...rows].sort((a, b) => (a.wf_sharpe ?? -9) - (b.wf_sharpe ?? -9));
    const lab = r.map((s) => `${s.study} · ${s.instrument}`);
    return [
      { type: "scatter", mode: "markers", name: "Dev (In-Sample, gewählte Konfig.)", y: lab, x: r.map((s) => s.dev_sharpe),
        marker: { color: C.s4, size: 8, symbol: "circle-open" }, hovertemplate: "%{y}<br>Dev Sharpe %{x:.2f}<extra></extra>" },
      { type: "scatter", mode: "markers", name: "Walk-Forward OOS", y: lab, x: r.map((s) => s.wf_sharpe),
        marker: { color: C.s1, size: 9 }, hovertemplate: "%{y}<br>WF Sharpe %{x:.2f}<extra></extra>" },
      { type: "scatter", mode: "markers", name: "Holdout (letzte 20 %)", y: lab, x: r.map((s) => s.holdout_sharpe),
        marker: { color: C.s2, size: 9, symbol: "diamond" }, hovertemplate: "%{y}<br>Holdout Sharpe %{x:.2f}<extra></extra>" },
    ];
  }, [rows]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const v = data.verdicts ?? {};
  const paper = data.paper;
  const cols: Col[] = [
    { key: "study", label: "Studie" },
    { key: "instrument", label: "Markt" },
    { key: "timeframe", label: "TF" },
    { key: "verdict", label: "Urteil", render: (r) => <Verdict v={r.verdict} /> },
    { key: "dev_sharpe", label: "Dev Sharpe", align: "right", render: (r) => num(r.dev_sharpe) },
    { key: "wf_sharpe", label: "WF Sharpe", align: "right", render: (r) => num(r.wf_sharpe) },
    { key: "dsr", label: "DSR", align: "right", render: (r) => num(r.dsr) },
    { key: "pbo", label: "PBO", align: "right", render: (r) => num(r.pbo) },
    { key: "costs_x2_sharpe", label: "Sharpe @2×Kosten", align: "right", render: (r) => num(r.costs_x2_sharpe) },
    { key: "holdout_sharpe", label: "Holdout Sharpe", align: "right", render: (r) => num(r.holdout_sharpe) },
    { key: "holdout_trades", label: "Holdout Trades", align: "right", render: (r) => int(r.holdout_trades) },
    { key: "holdout_profit_factor", label: "Holdout PF", align: "right", render: (r) => num(r.holdout_profit_factor) },
    { key: "dev_trades", label: "Dev Trades", align: "right", render: (r) => int(r.dev_trades) },
  ];
  const scanner = Object.entries((data.scanner ?? {}) as Record<string, J>);
  const ml = Object.entries((data.ml ?? {}) as Record<string, J>);
  const regAll = (data.holdout_registry ?? {}) as Record<string, J>;
  const reg = Object.entries(regAll).filter(([k]) => !k.startsWith("_"));
  const archived = (Array.isArray(regAll._archived) ? regAll._archived : []) as J[];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Studien" value={int(data.n_studies)} />
        <Stat label="ACCEPT" value={int(v.ACCEPT ?? 0)} tone={(v.ACCEPT ?? 0) > 0 ? "good" : "neutral"} />
        <Stat label="CANDIDATE" value={int(v.CANDIDATE ?? 0)} />
        <Stat label="REJECT" value={int(v.REJECT ?? 0)} tone="bad" />
        <Stat label="Paper-Equity" value={paper?.final_equity_eur ? eur(paper.final_equity_eur) : eur(paper?.capital_eur)}
          hint={paper?.return !== undefined && paper?.return !== null ? `Rendite ${pct(paper.return, 2)}` : paper?.message ? "flach (keine validierte Strategie)" : "nicht gestartet"} />
        <Stat label="Aktive Paper-Strategien" value={int(paper?.n_strategies ?? 0)} />
      </div>
      <Card title="Sharpe-Ratio je Studie: In-Sample vs. Walk-Forward vs. Holdout"
        subtitle="Die Dev-Zahl ist die beste von n Gitter-Konfigurationen und daher optimistisch verzerrt. Maßgeblich sind WF-OOS und Holdout.">
        <Plot data={chart as never} height={Math.max(260, rows.length * 22 + 80)}
          layout={{ margin: { l: 220, r: 16, t: 36, b: 40 }, xaxis: { title: { text: "annualisierte Sharpe Ratio (nach Kosten)" }, zeroline: true } }} />
      </Card>
      <Card title="Alle Studien" subtitle="Urteil nach vorab festgelegten Kriterien: WF-PSR ≥ 0,95, DSR ≥ 0,95, PBO < 0,5, Holdout-PSR ≥ 0,90 (ACCEPT); teilweise erfüllt → CANDIDATE.">
        <DataTable rows={rows} cols={cols} initialSort={{ key: "wf_sharpe", desc: true }}
          onRowClick={(r) => (window.location.hash = `#lab?study=${r.file}`)} rowKey={(r) => r.file} />
        <p className="mt-2 text-[11px] text-ink2">Klick auf eine Zeile öffnet die Studie im Strategy Laboratory.</p>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Bedingungs-Scanner (Alpha Research)" subtitle="Tests je Markt, BH-signifikant in Discovery, out-of-sample bestätigt in der Validierungsstichprobe.">
          <table className="w-full text-xs tabular">
            <thead><tr className="text-ink2"><th className="text-left">Markt</th><th className="text-right">Tests</th><th className="text-right">BH-signifikant</th><th className="text-right">validiert</th></tr></thead>
            <tbody>
              {scanner.map(([s, d]) => (
                <tr key={s} className="border-t border-line/60"><td>{s}</td><td className="text-right">{int(d.n_tests)}</td>
                  <td className="text-right">{int(d.n_bh_significant_disc)}</td><td className="text-right">{int(d.n_validated)}</td></tr>
              ))}
            </tbody>
          </table>
          {!scanner.length && <Note>Scanner noch nicht gelaufen.</Note>}
        </Card>
        <Card title="Machine Learning vs. Benchmarks" subtitle="Mehrwert = signifikant besserer Log-Loss als Basisrate (Diebold-Mariano p < 0,05) und positive Netto-Sharpe.">
          <table className="w-full text-xs tabular">
            <thead><tr className="text-ink2"><th className="text-left">Markt</th><th className="text-left">bestes Modell (Log-Loss)</th><th className="text-right">Mehrwert?</th></tr></thead>
            <tbody>
              {ml.map(([s, d]) => (
                <tr key={s} className="border-t border-line/60"><td>{s}</td><td>{d.best}</td>
                  <td className={`text-right ${d.adds_value ? "text-good" : "text-crit"}`}>{d.adds_value ? "✓ ja" : "✕ nein"}</td></tr>
              ))}
            </tbody>
          </table>
          {!ml.length && <Note>ML-Walk-Forward noch nicht gelaufen.</Note>}
        </Card>
      </div>
      <Card title="Holdout-Register" subtitle="Jeder Zugriff auf die letzten 20 % der Daten wird protokolliert. Ein anderer Konfigurations-Hash wird verweigert; ein Zugriff vor Einführung der Sperre ist als kontaminiert markiert.">
        <table className="w-full text-xs">
          <thead><tr className="text-ink2"><th className="text-left">Studie | Markt</th><th className="text-left">erster Zugriff</th><th className="pr-4 text-right">Zugriffe</th><th className="text-left">Status</th></tr></thead>
          <tbody>
            {reg.map(([k, r]) => (
              <tr key={k} className="border-t border-line/60 align-top">
                <td className="py-1">{k}</td><td>{String(r.first_access ?? "").slice(0, 19)}</td>
                <td className="pr-4 text-right">{(r.accesses ?? []).length}</td>
                <td>{r.contaminated ? <span className="text-warn" title={(r.preguard_notes ?? []).join(" | ") + " " + (r.note ?? "")}>⚠ kontaminiert (Details: Hover)</span> : <span className="text-good">✓ sauber</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
          {archived.length > 0 && (
            <p className="mt-2 text-[11px] text-ink2">
              Archiviert (Auswertung auf fehlerhaften Daten, ungültig): {archived.map((a) => a.key).join(", ")}.
              Grund: {String(archived[0]?.reason ?? "")}
            </p>
          )}
      </Card>
    </div>
  );
}
