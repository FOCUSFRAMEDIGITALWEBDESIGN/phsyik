import { useEffect, useState, type ReactNode } from "react";
import Overview from "./sections/Overview";
import PaperTrading from "./sections/PaperTrading";
import AlphaResearch from "./sections/AlphaResearch";
import StrategyLab from "./sections/StrategyLab";
import Backtesting from "./sections/Backtesting";
import MarketScanner from "./sections/MarketScanner";
import Heatmaps from "./sections/Heatmaps";
import Regimes from "./sections/Regimes";
import RiskManagement from "./sections/RiskManagement";
import MonteCarlo from "./sections/MonteCarlo";
import TradeHistory from "./sections/TradeHistory";
import Reports from "./sections/Reports";

const SECTIONS: { id: string; label: string; render: () => ReactNode }[] = [
  { id: "overview", label: "Portfolio Overview", render: () => <Overview /> },
  { id: "paper", label: "Live Paper Trading", render: () => <PaperTrading /> },
  { id: "alpha", label: "Alpha Research", render: () => <AlphaResearch /> },
  { id: "lab", label: "Strategy Laboratory", render: () => <StrategyLab /> },
  { id: "backtest", label: "Backtesting", render: () => <Backtesting /> },
  { id: "scanner", label: "Market Scanner", render: () => <MarketScanner /> },
  { id: "heatmaps", label: "Probability Heatmaps", render: () => <Heatmaps /> },
  { id: "regimes", label: "Market Regimes", render: () => <Regimes /> },
  { id: "risk", label: "Risk Management", render: () => <RiskManagement /> },
  { id: "montecarlo", label: "Monte Carlo Simulation", render: () => <MonteCarlo /> },
  { id: "trades", label: "Trade History", render: () => <TradeHistory /> },
  { id: "reports", label: "Research Reports", render: () => <Reports /> },
];

function current(): string {
  const h = window.location.hash.replace(/^#\/?/, "").split("?")[0];
  return SECTIONS.some((s) => s.id === h) ? h : "overview";
}

export default function App() {
  const [sec, setSec] = useState(current());
  useEffect(() => {
    const f = () => setSec(current());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  const active = SECTIONS.find((s) => s.id === sec)!;
  return (
    <div className="flex min-h-screen">
      <nav className="sticky top-0 h-screen w-56 shrink-0 overflow-y-auto border-r border-line bg-surface px-3 py-4">
        <div className="mb-1 px-2 text-base font-bold tracking-wide text-ink">QUANT ENGINE</div>
        <div className="mb-4 px-2 text-[11px] text-ink2">Automated Alpha Research</div>
        <ul className="space-y-0.5">
          {SECTIONS.map((s) => (
            <li key={s.id}>
              <a href={`#${s.id}`}
                className={`block rounded px-2 py-1.5 text-sm ${s.id === sec ? "bg-s1/20 text-ink" : "text-ink2 hover:bg-surface2 hover:text-ink"}`}>
                {s.label}
              </a>
            </li>
          ))}
        </ul>
        <div className="mt-6 rounded border border-warn/40 bg-warn/10 p-2 text-[11px] leading-snug text-ink">
          <span className="font-semibold text-warn">⚑ Nur Paper Trading.</span> Es werden keine Echtgeld-Orders erzeugt.
        </div>
      </nav>
      <main className="min-w-0 flex-1 p-6">
        <h1 className="mb-4 text-xl font-semibold text-ink">{active.label}</h1>
        {active.render()}
      </main>
    </div>
  );
}
