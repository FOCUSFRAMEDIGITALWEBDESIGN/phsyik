/* eslint-disable @typescript-eslint/no-explicit-any */
export type J = Record<string, any>;

export type StudyRow = {
  file: string; study: string; instrument: string; timeframe: string; verdict: string; selected: string;
  n_trials: number; dev_sharpe: number; dev_cagr: number; dev_mdd: number; dev_trades: number;
  dev_win_rate: number; dev_profit_factor: number; wf_sharpe: number; dsr: number; pbo: number;
  costs_x2_sharpe: number; holdout_sharpe: number | null; holdout_return: number | null;
  holdout_trades: number | null; holdout_win_rate: number | null; holdout_profit_factor: number | null;
  reference?: J;
};

export const SYMBOLS = ["SPX500", "NDX100", "DAX40", "XAUUSD", "EURUSD", "GBPUSD", "BTCUSD", "ETHUSD"] as const;
export type Sym = (typeof SYMBOLS)[number];
