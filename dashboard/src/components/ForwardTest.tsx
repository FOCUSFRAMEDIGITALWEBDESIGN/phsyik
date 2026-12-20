import { useState } from "react";
import Plot, { C } from "./Plot";
import { Button, Card, DataTable, ErrorBox, Loading, Note, Stat, Verdict } from "./ui";
import { sendJSON, useApi } from "../lib/api";
import { eur, num, pct } from "../lib/format";
import type { J } from "../lib/types";

/** Pre-registered forward test of the only CANDIDATE strategy (TSMOM). All values come from
 *  results/paper/forward_*_status.json (python -m quant_engine forward). */
export default function ForwardTest() {
  const fw = useApi<J>("/api/paper/forward");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const refresh = async () => {
    setBusy(true);
    setErr(null);
    try {
      await sendJSON("/api/paper/forward/update");
      fw.reload();
    } catch (e) {
      setErr(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  if (fw.loading) return <Card title="Vorab registrierter Forward-Test"><Loading /></Card>;
  if (fw.error) return <Card title="Vorab registrierter Forward-Test"><Note>Kein Forward-Test registriert ({fw.error}).</Note></Card>;
  const d = fw.data ?? {};
  const reg = d.registration ?? {};
  const perf = d.performance ?? {};
  const eq = d.equity?.t?.length ? [{ type: "scatter", mode: "lines", name: "Forward-Equity (EUR)", x: d.equity.t, y: d.equity.equity, line: { color: C.s1, width: 2 } }] : [];
  return (
    <Card title={`Vorab registrierter Forward-Test: ${reg.study} ${reg.label}`}
      subtitle="Einzige Strategie mit CANDIDATE-Status. Der Holdout ist verbraucht; nur Tage nach der Registrierung zählen. Konfiguration und Regeln sind eingefroren."
      right={<Button onClick={refresh} disabled={busy}>{busy ? "Rechne …" : "Neu berechnen"}</Button>}>
      {err && <ErrorBox error={err} />}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Status" value={d.status ?? "–"} />
        <Stat label="Registriert" value={String(reg.registered_at ?? "").slice(0, 10)} hint={`Start ${reg.start_date}`} />
        <Stat label="Datenstand" value={d.data_last_date ?? "–"} hint={`letztes Rebalancing ${d.last_rebalance ?? "–"}`} />
        <Stat label="Forward-Tage" value={String(perf.n_days ?? 0)} hint={`Mindestdauer ${reg.rules?.min_days ?? "–"} Kalendertage`} />
        <Stat label="Forward-Rendite" value={pct(perf.total_return, 2)} hint={perf.sharpe != null ? `Sharpe ${num(perf.sharpe)}` : "noch keine Daten"} />
        <Stat label="Bruttohebel" value={num(d.gross_leverage)} hint={`Kapital ${eur(reg.capital_eur)}`} />
      </div>
      <div className="mt-3 grid gap-4 lg:grid-cols-2">
        <div>
          <h4 className="mb-1 text-xs font-semibold text-ink2">Zielpositionen (Paper)</h4>
          <DataTable rows={(d.target_positions ?? []) as J[]} cols={[
            { key: "asset", label: "Markt" },
            { key: "side", label: "Richtung" },
            { key: "lookback_return_at_rebalance", label: "Momentum (Signal)", align: "right", render: (r) => pct(r.lookback_return_at_rebalance, 1) },
            { key: "weight", label: "Gewicht", align: "right", render: (r) => pct(r.weight, 1) },
            { key: "target_notional_eur", label: "Ziel-Nominal", align: "right", render: (r) => eur(r.target_notional_eur) },
          ]} />
        </div>
        <div className="space-y-2 text-xs">
          <h4 className="font-semibold text-ink2">Eingefrorene Regeln</h4>
          <div className="flex items-center gap-2"><span className="text-ink2">Herkunft:</span> <Verdict v={reg.source_verdict} /></div>
          <div><span className="text-ink2">Parameter:</span> <code>{JSON.stringify(reg.params)}</code></div>
          <div><span className="text-ink2">Annahme:</span> {reg.rules?.accept}</div>
          <div><span className="text-ink2">Abbruch:</span> {reg.rules?.abort}</div>
          <div><span className="text-ink2">Änderungen:</span> {reg.rules?.changes}</div>
          <p className="text-ink2">{d.note}</p>
        </div>
      </div>
      {eq.length > 0 ? <Plot data={eq as never} height={240} /> : <p className="mt-3 text-xs text-ink2">Noch keine Forward-Daten: Die Bewertung beginnt mit dem ersten Handelstag nach der Registrierung ({reg.start_date}). Neue Tagesdaten mit <code>python -m quant_engine forward --refresh</code> laden.</p>}
    </Card>
  );
}
