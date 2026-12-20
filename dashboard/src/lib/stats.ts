// Client-side calculations on real trade samples delivered by the API.
export function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function quantile(sorted: number[], q: number) {
  if (!sorted.length) return NaN;
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos), hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}

export function tradeStats(r: number[]) {
  // r: per-trade returns (fraction)
  const wins = r.filter((x) => x > 0), losses = r.filter((x) => x < 0);
  const gp = wins.reduce((a, b) => a + b, 0), gl = losses.reduce((a, b) => a + b, 0);
  const n = r.length;
  const mean = n ? r.reduce((a, b) => a + b, 0) / n : NaN;
  const sd = n > 1 ? Math.sqrt(r.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1)) : NaN;
  const winRate = n ? wins.length / n : NaN;
  const avgWin = wins.length ? gp / wins.length : 0, avgLoss = losses.length ? -gl / losses.length : 0;
  let streak = 0, maxStreak = 0;
  for (const x of r) { streak = x < 0 ? streak + 1 : 0; maxStreak = Math.max(maxStreak, streak); }
  return { n, mean, sd, t: n > 1 ? (mean / sd) * Math.sqrt(n) : NaN, winRate, avgWin, avgLoss,
    payoff: avgLoss > 0 ? avgWin / avgLoss : NaN, pf: gl < 0 ? gp / -gl : NaN,
    ev: winRate * avgWin - (1 - winRate) * avgLoss, maxLosingStreak: maxStreak,
    kelly: sd > 0 ? mean / (sd * sd) : NaN };
}

export type MCResult = {
  qPaths: { q: number; v: number[] }[]; finals: number[]; maxDD: number[]; pLoss: number; pRuin: number;
  medianFinal: number; p05Final: number; p95Final: number; medianDD: number; p95DD: number;
};

/** Bootstrap trade sequences (i.i.d. resampling) with leverage and extra cost per trade. */
export function monteCarlo(r: number[], opts: { sims: number; trades: number; leverage: number; extraCost: number; ruin: number; seed: number }): MCResult {
  const rnd = mulberry32(opts.seed);
  const { sims, trades, leverage, extraCost, ruin } = opts;
  const checkpoints = Math.min(trades, 100);
  const step = trades / checkpoints;
  const paths: Float64Array[] = [];
  const finals: number[] = [], maxDD: number[] = [];
  let ruined = 0;
  for (let s = 0; s < sims; s++) {
    let eq = 1, peak = 1, dd = 0, dead = false;
    const p = new Float64Array(checkpoints + 1);
    p[0] = 1;
    let next = 1;
    for (let i = 0; i < trades; i++) {
      if (!dead) {
        const x = r[Math.floor(rnd() * r.length)] - extraCost;
        eq *= Math.max(0, 1 + leverage * x);
        if (eq > peak) peak = eq;
        dd = Math.min(dd, eq / peak - 1);
        if (eq <= 1 - ruin) dead = true;
      }
      while (next <= checkpoints && i + 1 >= next * step - 1e-9) { p[next] = eq; next++; }
    }
    if (dead) ruined++;
    paths.push(p);
    finals.push(eq);
    maxDD.push(dd);
  }
  const qs = [0.05, 0.25, 0.5, 0.75, 0.95];
  const qPaths = qs.map((q) => ({ q, v: Array.from({ length: checkpoints + 1 }, (_, j) => {
    const col = paths.map((p) => p[j]).sort((a, b) => a - b);
    return quantile(col, q);
  }) }));
  const fs = [...finals].sort((a, b) => a - b), ds = [...maxDD].sort((a, b) => a - b);
  return { qPaths, finals, maxDD, pLoss: finals.filter((f) => f < 1).length / sims, pRuin: ruined / sims,
    medianFinal: quantile(fs, 0.5), p05Final: quantile(fs, 0.05), p95Final: quantile(fs, 0.95),
    medianDD: quantile(ds, 0.5), p95DD: quantile(ds, 0.05) };
}
