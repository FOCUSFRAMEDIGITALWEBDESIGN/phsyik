export const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
export const pct = (v: unknown, d = 1) => (isNum(v) ? `${(v * 100).toFixed(d)} %` : "–");
export const num = (v: unknown, d = 2) => (isNum(v) ? v.toFixed(d) : "–");
export const int = (v: unknown) => (isNum(v) ? Math.round(v).toLocaleString("de-DE") : "–");
export const bps = (v: unknown, d = 2) => (isNum(v) ? `${(v * 1e4).toFixed(d)} bp` : "–");
export const eur = (v: unknown) =>
  isNum(v) ? v.toLocaleString("de-DE", { style: "currency", currency: "EUR", maximumFractionDigits: 2 }) : "–";
export const pval = (v: unknown) => (isNum(v) ? (v < 1e-4 ? v.toExponential(1) : v.toFixed(4)) : "–");
