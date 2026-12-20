import { useMemo, useState, type ReactNode } from "react";
import { isNum } from "../lib/format";

export function Card({ title, subtitle, children, right, className = "" }: {
  title?: ReactNode; subtitle?: ReactNode; children: ReactNode; right?: ReactNode; className?: string;
}) {
  return (
    <section className={`rounded-lg border border-line bg-surface p-4 ${className}`}>
      {(title || right) && (
        <header className="mb-3 flex items-start justify-between gap-3">
          <div>
            {title && <h3 className="text-sm font-semibold text-ink">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-xs text-ink2">{subtitle}</p>}
          </div>
          {right}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "good" | "bad" | "neutral" }) {
  const color = tone === "good" ? "text-good" : tone === "bad" ? "text-crit" : "text-ink";
  return (
    <div className="rounded-md border border-line bg-surface2 px-3 py-2">
      <div className="text-[11px] uppercase tracking-wide text-ink2">{label}</div>
      <div className={`mt-0.5 text-lg font-semibold ${color}`}>{value}</div>
      {hint && <div className="text-[11px] text-ink2">{hint}</div>}
    </div>
  );
}

const VERDICT_STYLE: Record<string, { cls: string; icon: string }> = {
  ACCEPT: { cls: "bg-good/15 text-good border-good/40", icon: "✓" },
  CANDIDATE: { cls: "bg-warn/15 text-warn border-warn/40", icon: "◐" },
  REJECT: { cls: "bg-crit/15 text-crit border-crit/40", icon: "✕" },
};

export function Verdict({ v }: { v?: string | null }) {
  const key = (v ?? "").split(" ")[0];
  const s = VERDICT_STYLE[key] ?? { cls: "bg-surface2 text-ink2 border-line", icon: "?" };
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-semibold ${s.cls}`}>
      <span aria-hidden>{s.icon}</span>
      {key || "n/a"}
    </span>
  );
}

export function Check({ ok, label }: { ok: boolean | null | undefined; label: string }) {
  return (
    <span className={`inline-flex items-center gap-1 text-xs ${ok ? "text-good" : "text-crit"}`}>
      <span aria-hidden>{ok ? "✓" : "✕"}</span>
      <span className="text-ink2">{label}</span>
    </span>
  );
}

export function Loading({ what = "Lade Daten" }: { what?: string }) {
  return <div className="p-4 text-sm text-ink2">{what} …</div>;
}

export function ErrorBox({ error }: { error: string }) {
  return (
    <div className="rounded-md border border-crit/40 bg-crit/10 p-3 text-sm text-ink">
      <span className="font-semibold text-crit">⚠ Nicht verfügbar: </span>
      {error}
    </div>
  );
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="rounded-md border border-line bg-surface2 p-2 text-xs leading-relaxed text-ink2">{children}</p>;
}

export function Select<T extends string | number>({ label, value, options, onChange, format }: {
  label: string; value: T; options: readonly T[]; onChange: (v: T) => void; format?: (v: T) => string;
}) {
  return (
    <label className="flex items-center gap-2 text-xs text-ink2">
      {label}
      <select
        className="rounded border border-line bg-surface2 px-2 py-1 text-sm text-ink"
        value={String(value)}
        onChange={(e) => {
          const raw = e.target.value;
          const found = options.find((o) => String(o) === raw);
          if (found !== undefined) onChange(found);
        }}
      >
        {options.map((o) => (
          <option key={String(o)} value={String(o)}>
            {format ? format(o) : String(o)}
          </option>
        ))}
      </select>
    </label>
  );
}

export function NumberInput({ label, value, onChange, step = 1, min, max }: {
  label: string; value: number; onChange: (v: number) => void; step?: number; min?: number; max?: number;
}) {
  return (
    <label className="flex items-center gap-2 text-xs text-ink2">
      {label}
      <input
        type="number"
        className="w-24 rounded border border-line bg-surface2 px-2 py-1 text-sm text-ink tabular"
        value={value}
        step={step}
        min={min}
        max={max}
        onChange={(e) => {
          const v = Number(e.target.value);
          if (Number.isFinite(v)) onChange(v);
        }}
      />
    </label>
  );
}

export function Button({ children, onClick, tone = "default", disabled }: {
  children: ReactNode; onClick: () => void; tone?: "default" | "danger" | "primary"; disabled?: boolean;
}) {
  const cls = tone === "danger"
    ? "border-crit/60 bg-crit/20 text-ink hover:bg-crit/35"
    : tone === "primary"
      ? "border-s1/60 bg-s1/20 text-ink hover:bg-s1/35"
      : "border-line bg-surface2 text-ink hover:bg-line";
  return (
    <button disabled={disabled} onClick={onClick}
      className={`rounded border px-3 py-1.5 text-sm font-medium disabled:opacity-40 ${cls}`}>
      {children}
    </button>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Row = Record<string, any>;

export type Col<R = Row> = {
  key: string;
  label: string;
  render?: (r: R) => ReactNode;
  value?: (r: R) => number | string | null | undefined;
  align?: "left" | "right";
};

export function DataTable({ rows, cols, initialSort, max = 500, onRowClick, rowKey }: {
  rows: Row[]; cols: Col<Row>[]; initialSort?: { key: string; desc: boolean }; max?: number;
  onRowClick?: (r: Row) => void; rowKey?: (r: Row, i: number) => string;
}) {
  type R = Row;
  const [sort, setSort] = useState(initialSort ?? null);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = cols.find((c) => c.key === sort.key);
    const get = (r: R) => (col?.value ? col.value(r) : (r as Record<string, unknown>)[sort.key]);
    return [...rows].sort((a, b) => {
      const va = get(a), vb = get(b);
      const na = va === null || va === undefined || (typeof va === "number" && !isNum(va));
      const nb = vb === null || vb === undefined || (typeof vb === "number" && !isNum(vb));
      if (na && nb) return 0;
      if (na) return 1;
      if (nb) return -1;
      const c = typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb));
      return sort.desc ? -c : c;
    });
  }, [rows, cols, sort]);
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-xs tabular">
        <thead>
          <tr className="border-b border-line text-ink2">
            {cols.map((c) => (
              <th key={c.key}
                className={`cursor-pointer select-none whitespace-nowrap px-2 py-1.5 font-medium ${c.align === "right" ? "text-right" : "text-left"}`}
                onClick={() => setSort((s) => ({ key: c.key, desc: s?.key === c.key ? !s.desc : true }))}>
                {c.label}
                {sort?.key === c.key ? (sort.desc ? " ↓" : " ↑") : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.slice(0, max).map((r, i) => (
            <tr key={rowKey ? rowKey(r, i) : i}
              className={`border-b border-line/60 hover:bg-surface2 ${onRowClick ? "cursor-pointer" : ""}`}
              onClick={() => onRowClick?.(r)}>
              {cols.map((c) => (
                <td key={c.key} className={`whitespace-nowrap px-2 py-1 ${c.align === "right" ? "text-right" : "text-left"}`}>
                  {c.render ? c.render(r) : String((r as Record<string, unknown>)[c.key] ?? "–")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > max && <p className="mt-1 text-[11px] text-ink2">{max} von {rows.length} Zeilen angezeigt.</p>}
    </div>
  );
}
