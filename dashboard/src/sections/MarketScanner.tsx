import { useMemo, useState } from "react";
import Plot, { C } from "../components/Plot";
import SymbolSelect from "../components/SymbolSelect";
import { Card, DataTable, ErrorBox, Loading, Note, Select } from "../components/ui";
import { useApi } from "../lib/api";
import { num, pct } from "../lib/format";
import type { J, Sym } from "../lib/types";

const TFS = ["5m", "15m", "1h", "4h", "1d"] as const;

export default function MarketScanner() {
  const scan = useApi<J[]>("/api/market_scanner");
  const [sym, setSym] = useState<Sym>("XAUUSD");
  const [tf, setTf] = useState<(typeof TFS)[number]>("1h");
  const bars = useApi<J>(`/api/bars/${sym}?tf=${tf}&limit=${tf === "1d" ? 750 : 1000}`);
  const candle = useMemo(() => bars.data ? [{
    type: "candlestick", x: bars.data.t, open: bars.data.open, high: bars.data.high, low: bars.data.low, close: bars.data.close,
    increasing: { line: { color: C.s1 }, fillcolor: C.s1 }, decreasing: { line: { color: C.s8 }, fillcolor: C.s8 }, name: sym,
  }] : [], [bars.data, sym]);
  return (
    <div className="space-y-4">
      <Note>
        Aktueller Zustand je Markt, berechnet aus den zuletzt gespeicherten 1-Minuten-Daten (Stundenbars). Die frei verfügbaren
        Quellen enden zu unterschiedlichen Zeitpunkten (HistData bis März 2025, Krypto aktueller). Der Zeitstempel der letzten Bar
        steht in jeder Zeile. Ohne Live-Feed ist das kein Echtzeit-Scanner.
      </Note>
      <Card title="Marktzustand">
        {scan.loading && !scan.data ? <Loading what="Berechne Indikatoren" /> : scan.error ? <ErrorBox error={scan.error} /> : (
          <DataTable rows={scan.data ?? []} onRowClick={(r) => setSym(r.symbol)} cols={[
            { key: "symbol", label: "Markt" }, { key: "last_time", label: "letzte Bar (UTC)", render: (r) => String(r.last_time).slice(0, 16) },
            { key: "last", label: "Kurs", align: "right", render: (r) => num(r.last, r.last < 10 ? 5 : 2) },
            { key: "ret_24h", label: "24 h", align: "right", render: (r) => <span className={r.ret_24h >= 0 ? "text-good" : "text-crit"}>{pct(r.ret_24h, 2)}</span> },
            { key: "ret_5d", label: "120 h", align: "right", render: (r) => <span className={r.ret_5d >= 0 ? "text-good" : "text-crit"}>{pct(r.ret_5d, 2)}</span> },
            { key: "mom_atr_24", label: "Momentum/ATR (24 h)", align: "right", render: (r) => num(r.mom_atr_24) },
            { key: "trend_er_48", label: "Efficiency Ratio (48 h)", align: "right", render: (r) => num(r.trend_er_48, 3) },
            { key: "rv_pct", label: "Vol.-Perzentil (120 T)", align: "right", render: (r) => pct(r.rv_pct, 0) },
            { key: "atr_pct_of_price", label: "ATR/Kurs (1 h)", align: "right", render: (r) => pct(r.atr_pct_of_price, 3) },
          ]} />
        )}
        <p className="mt-2 text-[11px] text-ink2">Klick auf eine Zeile wählt den Markt für den Chart.</p>
      </Card>
      <Card title={`${sym} · ${tf}`} right={<div className="flex gap-3"><SymbolSelect value={sym} onChange={setSym} /><Select label="TF" value={tf} options={TFS} onChange={setTf} /></div>}>
        {bars.loading && !bars.data ? <Loading /> : bars.error ? <ErrorBox error={bars.error} /> : (
          <Plot data={candle as never} height={420} layout={{ xaxis: { rangeslider: { visible: false } }, showlegend: false }} />
        )}
      </Card>
    </div>
  );
}
