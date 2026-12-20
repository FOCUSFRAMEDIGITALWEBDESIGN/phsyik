import { useMemo, useState } from "react";
import StudyPicker from "../components/StudyPicker";
import { Card, DataTable, ErrorBox, Loading, Note, Select, Stat } from "../components/ui";
import { useApi } from "../lib/api";
import { int, num, pct } from "../lib/format";
import { tradeStats } from "../lib/stats";
import type { J } from "../lib/types";

const SIDES = ["alle", "long", "short"] as const;

export default function TradeHistory() {
  const [file, setFile] = useState<string | null>(null);
  const { data: r, error, loading } = useApi<J>(file ? `/api/studies/${file}` : null);
  const paper = useApi<J>("/api/paper/status");
  const [side, setSide] = useState<(typeof SIDES)[number]>("alle");
  const [reason, setReason] = useState("alle");
  const all: J[] = useMemo(() => r?.trades_sample ?? [], [r]);
  const reasons = useMemo(() => ["alle", ...new Set(all.map((t) => String(t.exit_reason ?? "")))], [all]);
  const rows = useMemo(() => all.filter((t) => (side === "alle" || (side === "long" ? t.side > 0 : t.side < 0)) && (reason === "alle" || t.exit_reason === reason)), [all, side, reason]);
  const st = useMemo(() => tradeStats(rows.map((t) => t.ret_notional)), [rows]);
  const fills: J[] = (paper.data?.journal_tail ?? []).filter((j: J) => j.event === "FILL");
  return (
    <div className="space-y-4">
      <StudyPicker value={file} onChange={setFile} />
      {loading && !r ? <Loading /> : error ? <ErrorBox error={error} /> : r && (
        <Card title="Backtest-Trades (letzte 400 der Entwicklungsphase, gewählte Konfiguration)"
          right={<div className="flex gap-3"><Select label="Seite" value={side} options={SIDES} onChange={setSide} /><Select label="Exit" value={reason} options={reasons} onChange={setReason} /></div>}>
          <div className="mb-3 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Stat label="Trades (Filter)" value={int(st.n)} />
            <Stat label="Win-Rate" value={pct(st.winRate)} />
            <Stat label="Profit-Faktor" value={num(st.pf)} />
            <Stat label="Ø Trade" value={`${num(st.mean * 1e4)} bp`} />
            <Stat label="Payoff" value={num(st.payoff)} />
            <Stat label="max. Verlustserie" value={int(st.maxLosingStreak)} />
          </div>
          <DataTable rows={[...rows].reverse()} cols={[
            { key: "entry_time", label: "Einstieg (UTC)", render: (t) => String(t.entry_time).slice(0, 16) },
            { key: "exit_time", label: "Ausstieg (UTC)", render: (t) => String(t.exit_time).slice(0, 16) },
            { key: "side", label: "Seite", render: (t) => (t.side > 0 ? "long" : "short") },
            { key: "entry_price", label: "Einstieg", align: "right", render: (t) => num(t.entry_price, 4) },
            { key: "exit_price", label: "Ausstieg", align: "right", render: (t) => num(t.exit_price, 4) },
            { key: "ret_notional", label: "Rendite (bp)", align: "right", render: (t) => <span className={t.ret_notional >= 0 ? "text-good" : "text-crit"}>{num(t.ret_notional * 1e4)}</span> },
            { key: "pnl", label: "PnL (€ auf 10k)", align: "right", render: (t) => num(t.pnl) },
            { key: "mfe", label: "MFE bp", align: "right", render: (t) => num(t.mfe * 1e4, 1) },
            { key: "mae", label: "MAE bp", align: "right", render: (t) => num(t.mae * 1e4, 1) },
            { key: "bars_held", label: "Bars", align: "right", render: (t) => int(t.bars_held) },
            { key: "exit_reason", label: "Exit", render: (t) => t.exit_reason ?? "" },
            { key: "tag", label: "Signal", render: (t) => t.tag ?? "" },
          ]} />
        </Card>
      )}
      <Card title="Paper-Trading-Fills (letzter Lauf)">
        {fills.length ? (
          <DataTable rows={[...fills].reverse()} cols={[
            { key: "ts", label: "Zeit" }, { key: "strategy", label: "Strategie" },
            { key: "qty", label: "Menge", align: "right", render: (j) => num(j.qty, 4) }, { key: "price", label: "Preis", align: "right", render: (j) => num(j.price, 4) },
            { key: "reason", label: "Grund" },
          ]} />
        ) : <Note>Keine Paper-Fills vorhanden.</Note>}
      </Card>
    </div>
  );
}
