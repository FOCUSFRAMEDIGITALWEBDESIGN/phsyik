import { Fragment, useMemo, useState } from "react";
import Plot, { C } from "../components/Plot";
import ForwardTest from "../components/ForwardTest";
import { useStudies } from "../components/StudyPicker";
import { Button, Card, DataTable, ErrorBox, Loading, Note, NumberInput, Stat, Verdict } from "../components/ui";
import { sendJSON, useApi } from "../lib/api";
import { eur, int, num, pct } from "../lib/format";
import type { J } from "../lib/types";

export default function PaperTrading() {
  const status = useApi<J>("/api/paper/status");
  const kill = useApi<{ active: boolean; detail: string | null }>("/api/paper/kill");
  const brokers = useApi<J>("/api/paper/brokers");
  const studies = useStudies();
  const [days, setDays] = useState(30);
  const [capital, setCapital] = useState(10000);
  const [dll, setDll] = useState(2);
  const [ddk, setDdk] = useState(10);
  const [gross, setGross] = useState(2);
  const [mech, setMech] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const run = async (mechanics: boolean) => {
    setBusy(true);
    setErr(null);
    const q = new URLSearchParams({ days: String(days), capital_eur: String(capital), daily_loss_limit: String(dll / 100),
      max_drawdown_kill: String(ddk / 100), max_gross_leverage: String(gross) });
    if (mechanics && mech.length) q.set("mechanics_keys", mech.join(","));
    try {
      await sendJSON(`/api/paper/run?${q.toString()}`);
      status.reload();
      kill.reload();
    } catch (e) {
      setErr(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  const toggleKill = async () => {
    try {
      await sendJSON("/api/paper/kill", kill.data?.active ? "DELETE" : "POST");
      kill.reload();
      status.reload();
    } catch (e) {
      setErr(String((e as Error).message));
    }
  };
  const s = status.data;
  const eq = useMemo(() => s?.equity
    ? [{ type: "scatter", mode: "lines", name: "Equity (EUR)", x: s.equity.t, y: s.equity.v, line: { color: C.s1, width: 2 },
        hovertemplate: "%{x}<br>%{y:,.2f} €<extra></extra>" }]
    : [], [s]);
  const mechOptions = (studies.data?.studies ?? []).filter((r) => !["tsmom", "overnight_drift"].some((d) => r.study.startsWith(d)) && !r.study.startsWith("pairs"));
  const journal: J[] = s?.journal_tail ?? [];
  const riskEvents: J[] = s?.risk?.state?.events ?? [];
  return (
    <div className="space-y-4">
      <Note>
        Der Paper-Loop verarbeitet Daten Bar für Bar wie im Live-Betrieb und routet Orders an den lokalen Paper-Broker
        (Spread, Slippage und Kommission wie im Backtest; Basiswährung EUR). Ein Live-Feed (Alpaca, Börsen-APIs) ist aus
        dieser Umgebung nicht erreichbar. Deshalb läuft der Loop im <b>Replay-Modus</b> über die jüngsten gespeicherten Daten.
        Standardmäßig werden <b>nur validierte Strategien</b> (ACCEPT/CANDIDATE) gehandelt. Echtgeld-Orders sind technisch ausgeschlossen:
        Der Alpaca-Adapter akzeptiert ausschließlich den Paper-Endpoint.
      </Note>
      {kill.data?.active && (
        <div className="rounded-md border border-crit/50 bg-crit/15 p-3 text-sm"><b className="text-crit">⛔ Kill-Switch aktiv:</b> {kill.data.detail}</div>
      )}
      {err && <ErrorBox error={err} />}
      <ForwardTest />
      <Card title="Steuerung" right={<Button tone={kill.data?.active ? "default" : "danger"} onClick={toggleKill}>{kill.data?.active ? "Kill-Switch zurücksetzen" : "⛔ Kill-Switch auslösen"}</Button>}>
        <div className="flex flex-wrap items-end gap-4">
          <NumberInput label="Replay-Tage" value={days} onChange={setDays} min={1} max={365} />
          <NumberInput label="Kapital €" value={capital} onChange={setCapital} step={1000} min={100} />
          <NumberInput label="Tagesverlustlimit %" value={dll} onChange={setDll} step={0.5} min={0.1} />
          <NumberInput label="Drawdown-Kill %" value={ddk} onChange={setDdk} step={1} min={1} />
          <NumberInput label="max. Brutto-Hebel" value={gross} onChange={setGross} step={0.5} min={0.1} />
          <Button tone="primary" disabled={busy || !!kill.data?.active} onClick={() => run(false)}>{busy ? "läuft …" : "Validiertes Portfolio starten"}</Button>
        </div>
        <details className="mt-4">
          <summary className="cursor-pointer text-xs text-ink2">Mechanik-Test mit nicht validierten Konfigurationen (Ergebnis wird als „kein Edge-Nachweis“ markiert)</summary>
          <div className="mt-2 grid max-h-48 grid-cols-1 gap-1 overflow-y-auto md:grid-cols-2 xl:grid-cols-3">
            {mechOptions.map((r) => {
              const key = `${r.study}:${r.instrument}`;
              return (
                <label key={key} className="flex items-center gap-2 text-xs text-ink2">
                  <input type="checkbox" checked={mech.includes(key)}
                    onChange={(e) => setMech((m) => e.target.checked ? [...m, key] : m.filter((x) => x !== key))} />
                  {key} <Verdict v={r.verdict} />
                </label>
              );
            })}
          </div>
          <div className="mt-2"><Button disabled={busy || !mech.length || !!kill.data?.active} onClick={() => run(true)}>Mechanik-Test starten</Button></div>
        </details>
      </Card>
      {status.loading && !s ? <Loading /> : status.error ? <ErrorBox error={status.error} /> : s && (
        <>
          {s.warning && <div className="rounded-md border border-warn/50 bg-warn/10 p-3 text-sm"><b className="text-warn">⚑ </b>{s.warning}</div>}
          {s.message && <Note>{s.message}</Note>}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Stat label="Modus" value={s.mode ?? "–"} hint={s.generated ? `Lauf ${String(s.generated).slice(0, 19)}` : undefined} />
            <Stat label="Startkapital" value={eur(s.capital_eur)} />
            <Stat label="Equity" value={eur(s.final_equity_eur)} />
            <Stat label="Rendite" value={pct(s.return, 2)} tone={(s.return ?? 0) >= 0 ? "good" : "bad"} />
            <Stat label="Max. Drawdown" value={pct(s.max_drawdown, 2)} />
            <Stat label="Fills" value={int(s.n_fills)} hint={s.start ? `${String(s.start).slice(0, 10)} → ${String(s.end).slice(0, 10)}` : undefined} />
          </div>
          {eq.length > 0 && <Card title="Paper-Equity (Tagesende, EUR)"><Plot data={eq as never} height={280} /></Card>}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Strategien im Portfolio">
              {(s.strategies ?? []).length ? (
                <DataTable rows={s.strategies as J[]} cols={[
                  { key: "key", label: "Strategie" },
                  { key: "verdict", label: "Urteil", render: (r) => <Verdict v={r.verdict} /> },
                  { key: "weight", label: "Gewicht", align: "right", render: (r) => pct(r.weight, 0) },
                  { key: "params", label: "Parameter (eingefroren)", render: (r) => <code className="text-[11px]">{JSON.stringify(r.params)}</code> },
                ]} />
              ) : <Note>Keine Strategie im Portfolio.</Note>}
            </Card>
            <Card title="Offene Positionen & Risiko">
              <table className="w-full text-xs tabular"><tbody>
                {Object.entries((s.positions ?? {}) as Record<string, number>).map(([k, q]) => (
                  <tr key={k} className="border-b border-line/60"><td>{k}</td><td className="text-right">{num(q, 4)}</td></tr>
                ))}
              </tbody></table>
              {!Object.keys(s.positions ?? {}).length && <p className="text-xs text-ink2">Keine offenen Positionen.</p>}
              {s.risk && (
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <span className="text-ink2">Peak-Equity</span><span className="tabular">{eur(s.risk.state?.peak_equity)}</span>
                  <span className="text-ink2">Kill-Switch (Lauf)</span><span>{s.risk.state?.killed ? `⛔ ${s.risk.state.kill_reason}` : "✓ inaktiv"}</span>
                  {Object.entries((s.risk.limits ?? {}) as Record<string, unknown>).map(([k, v]) => (
                    <Fragment key={k}><span className="text-ink2">{k}</span><span className="tabular break-all">{String(v)}</span></Fragment>
                  ))}
                </div>
              )}
            </Card>
          </div>
          {riskEvents.length > 0 && (
            <Card title="Risiko-Ereignisse">
              <DataTable rows={riskEvents} cols={[{ key: "ts", label: "Zeit" }, { key: "kind", label: "Art" }, { key: "msg", label: "Details" }]} />
            </Card>
          )}
          {journal.length > 0 && (
            <Card title="Trade-Journal (letzte 300 Einträge)" subtitle="Vollständiges Journal in results/paper/journal.duckdb">
              <DataTable rows={[...journal].reverse()} cols={[
                { key: "ts", label: "Zeit" }, { key: "strategy", label: "Strategie" }, { key: "event", label: "Ereignis" },
                { key: "qty", label: "Menge", align: "right", render: (r) => num(r.qty, 4) },
                { key: "price", label: "Preis", align: "right", render: (r) => num(r.price, 4) },
                { key: "reason", label: "Grund", render: (r) => r.reason ?? "" }, { key: "why", label: "Risiko-Check", render: (r) => r.why ?? "" },
              ]} />
            </Card>
          )}
        </>
      )}
      <Card title="Broker-Adapter">
        {brokers.data ? <pre className="whitespace-pre-wrap text-xs text-ink2">{JSON.stringify(brokers.data, null, 1)}</pre> : brokers.error ? <ErrorBox error={brokers.error} /> : <Loading />}
      </Card>
    </div>
  );
}
