"""Out-of-sample validation and overfitting diagnostics.

* Holdout guard - the last 20 % of each instrument's history is a final test set
  that research code cannot read without an explicit, logged unlock.
* Walk-forward analysis (rolling re-optimisation, stitched OOS returns).
* Combinatorially symmetric cross-validation -> Probability of Backtest
  Overfitting (Bailey, Borwein, Lopez de Prado & Zhu 2017).
* Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014).
* Purged K-fold CV with embargo (Lopez de Prado 2018) for ML models.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import itertools
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Iterable

import numpy as np
import pandas as pd
from scipy import stats

from ..config import HOLDOUT_FRACTION, RESULTS_DIR

HOLDOUT_REGISTRY = RESULTS_DIR / "holdout_registry.json"


# =========================================================================== holdout
def holdout_boundary(tdays: Iterable, frac: float = HOLDOUT_FRACTION) -> pd.Timestamp:
    """First trading day of the holdout (last ``frac`` of distinct trading days)."""
    d = pd.DatetimeIndex(sorted(pd.unique(pd.DatetimeIndex(list(tdays)))))
    k = int(math.floor(len(d) * (1 - frac)))
    return d[k]


def split_dev_holdout(bars: pd.DataFrame, frac: float = HOLDOUT_FRACTION) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    b = holdout_boundary(bars["tday"], frac)
    td = pd.DatetimeIndex(bars["tday"])
    return bars[td < b], bars[td >= b], b


def config_hash(obj: dict) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


class HoldoutGuard:
    """Registry enforcing *one* final evaluation per (study, instrument).

    ``unlock`` returns True the first time a study evaluates the holdout with a
    frozen configuration. A second request with a *different* configuration is
    refused (that would be selection on the test set) unless ``force`` is given,
    in which case the access is recorded as contaminated.
    """

    def __init__(self, path=HOLDOUT_REGISTRY):
        self.path = path
        self.reg = json.loads(path.read_text()) if path.exists() else {}

    def _save(self):
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.reg, indent=2, default=str))
        tmp.replace(self.path)  # atomic on POSIX

    @contextlib.contextmanager
    def _locked(self):
        """Exclusive lock + fresh read, so parallel study processes cannot overwrite each other."""
        with open(self.path.with_suffix(".lock"), "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                self.reg = json.loads(self.path.read_text()) if self.path.exists() else {}
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def unlock(self, study: str, instrument: str, config: dict, force: bool = False, note: str = "") -> bool:
        with self._locked():
            return self._unlock(study, instrument, config, force, note)

    def _unlock(self, study: str, instrument: str, config: dict, force: bool = False, note: str = "") -> bool:
        key = f"{study}|{instrument}"
        h = config_hash(config)
        rec = self.reg.get(key)
        now = datetime.now(timezone.utc).isoformat()
        if rec is None:
            self.reg[key] = {"config_hash": h, "config": config, "first_access": now, "accesses": [now],
                             "contaminated": False, "note": note}
            self._save()
            return True
        if rec.get("config_hash") is None:  # only pre-guard exposure recorded so far
            rec.update(config_hash=h, config=config, first_access=now, note=note)
            rec.setdefault("accesses", []).append(now)
            self._save()
            return True
        if rec["config_hash"] == h:
            rec["accesses"].append(now)
            self._save()
            return True
        if force:
            rec.setdefault("other_configs", []).append({"hash": h, "config": config, "time": now})
            rec["contaminated"] = True
            self._save()
            return True
        return False

    def status(self) -> dict:
        return self.reg


def invalidate_holdout_records(instrument: str, reason: str, overlap_note: str) -> list[str]:
    """The data of ``instrument`` changed (e.g. a corrupted period was removed), so earlier
    holdout evaluations are void. Their records are archived unchanged under ``_archived`` and
    replaced by records that are flagged contaminated, because the new holdout can overlap
    data whose results were already seen. Returns the affected keys."""
    g = HoldoutGuard()
    with g._locked():
        return _invalidate(g, instrument, reason, overlap_note)


def _invalidate(g: "HoldoutGuard", instrument: str, reason: str, overlap_note: str) -> list[str]:
    now = datetime.now(timezone.utc).isoformat()
    keys = [k for k in g.reg if not k.startswith("_") and k.split("|")[-1] == instrument]
    for k in keys:
        g.reg.setdefault("_archived", []).append({"key": k, "archived": now, "reason": reason, "record": g.reg[k]})
        g.reg[k] = {"config_hash": None, "accesses": [], "contaminated": True,
                    "preguard_notes": [f"{now[:10]}: {reason} {overlap_note}"]}
    g._save()
    return keys


def record_preguard_access(study: str, instrument: str, note: str):
    """Log holdout exposure that happened before the guard existed (transparency)."""
    g = HoldoutGuard()
    with g._locked():
        key = f"{study}|{instrument}"
        rec = g.reg.setdefault(key, {"config_hash": None, "accesses": [], "contaminated": True})
        rec["contaminated"] = True
        rec.setdefault("preguard_notes", []).append(note)
        g._save()


# =========================================================================== walk-forward
@dataclass
class WFWindow:
    train_start: pd.Timestamp
    train_end: pd.Timestamp  # exclusive
    test_start: pd.Timestamp
    test_end: pd.Timestamp  # exclusive


def walk_forward_windows(tdays, train_days: int = 756, test_days: int = 252,
                         anchored: bool = False) -> list[WFWindow]:
    d = pd.DatetimeIndex(sorted(pd.unique(pd.DatetimeIndex(list(tdays)))))
    out = []
    start = 0
    t0 = train_days
    while t0 + 20 < len(d):
        t1 = min(t0 + test_days, len(d))
        tr_s = 0 if anchored else max(0, t0 - train_days)
        out.append(WFWindow(d[tr_s], d[t0], d[t0], d[t1] if t1 < len(d) else d[-1] + pd.Timedelta(days=1)))
        t0 = t1
        start += 1
    return out


def walk_forward(returns_by_param: pd.DataFrame, windows: list[WFWindow],
                 score: Callable[[pd.Series], float] | None = None) -> dict:
    """Rolling selection: in each window pick the column (parameter set) with the best
    in-sample score on the train slice; append its returns on the test slice.

    ``returns_by_param``: daily returns, index = trading day, one column per parameter set.
    """
    if score is None:
        def score(x):
            s = x.std(ddof=1)
            return x.mean() / s if s and s > 0 else -np.inf
    oos = []
    chosen = []
    for w in windows:
        tr = returns_by_param[(returns_by_param.index >= w.train_start) & (returns_by_param.index < w.train_end)]
        te = returns_by_param[(returns_by_param.index >= w.test_start) & (returns_by_param.index < w.test_end)]
        if len(tr) < 20 or len(te) == 0:
            continue
        sc = tr.apply(score)
        best = sc.idxmax()
        chosen.append({"test_start": str(w.test_start.date()), "test_end": str(w.test_end.date()),
                       "param": best, "is_score": float(sc.max()),
                       "oos_sharpe_ann": float(_sr(te[best]) * math.sqrt(252))})
        oos.append(te[best])
    s = pd.concat(oos).sort_index() if oos else pd.Series(dtype=float)
    return {"oos_returns": s, "selections": chosen}


def _sr(x) -> float:
    x = np.asarray(x, float)
    s = x.std(ddof=1)
    return float(x.mean() / s) if s > 0 else 0.0


# =========================================================================== PBO
def pbo_cscv(M: np.ndarray, S: int = 16, metric: Callable[[np.ndarray], np.ndarray] | None = None) -> dict:
    """Probability of Backtest Overfitting via CSCV.

    M: T x N matrix of per-period returns for N strategy configurations.
    The T rows are split into S contiguous blocks; for every combination of S/2
    blocks as in-sample (IS) the best IS configuration is located and its
    relative rank among OOS performances is turned into a logit. PBO is the share
    of combinations where the IS-optimal configuration is below the OOS median.
    """
    M = np.asarray(M, float)
    T, N = M.shape
    if N < 2:
        return {"pbo": float("nan"), "n_combinations": 0}
    if metric is None:
        def metric(X):
            sd = X.std(axis=0, ddof=1)
            sd[sd == 0] = np.nan
            return np.nan_to_num(X.mean(axis=0) / sd, nan=-np.inf)
    S = max(2, S - S % 2)
    blocks = np.array_split(np.arange(T), S)
    combos = list(itertools.combinations(range(S), S // 2))
    logits, is_best, oos_of_best = [], [], []
    for c in combos:
        is_idx = np.concatenate([blocks[i] for i in c])
        oos_idx = np.concatenate([blocks[i] for i in range(S) if i not in c])
        is_perf = metric(M[is_idx])
        oos_perf = metric(M[oos_idx])
        n_star = int(np.argmax(is_perf))
        rank = stats.rankdata(oos_perf)[n_star] / (N + 1)
        rank = min(max(rank, 1e-6), 1 - 1e-6)
        logits.append(math.log(rank / (1 - rank)))
        is_best.append(is_perf[n_star])
        oos_of_best.append(oos_perf[n_star])
    logits = np.array(logits)
    # performance degradation slope on finite pairs only (a configuration without trades in a
    # block has metric -inf)
    xb, yb = np.asarray(is_best, float), np.asarray(oos_of_best, float)
    fin = np.isfinite(xb) & np.isfinite(yb)
    slope = float(np.polyfit(xb[fin], yb[fin], 1)[0]) if fin.sum() > 2 and len(set(xb[fin])) > 1 else float("nan")
    return {"pbo": float(np.mean(logits <= 0)), "n_combinations": len(combos), "logits": logits.tolist(),
            "perf_degradation_slope": slope, "prob_oos_loss": float(np.mean(np.array(oos_of_best) < 0))}


# =========================================================================== DSR
def expected_max_sharpe(n_trials: int, var_sr: float) -> float:
    """E[max SR] under the null of zero true Sharpe across n independent trials
    (Bailey & Lopez de Prado 2014, eq. via extreme value theory)."""
    if n_trials <= 1:
        return 0.0
    g = 0.5772156649015329
    z1 = stats.norm.ppf(1 - 1.0 / n_trials)
    z2 = stats.norm.ppf(1 - 1.0 / (n_trials * math.e))
    return math.sqrt(max(var_sr, 0.0)) * ((1 - g) * z1 + g * z2)


def deflated_sharpe(returns, n_trials: int, trial_sharpes=None, var_sr: float | None = None) -> dict:
    """Deflated Sharpe Ratio: PSR evaluated against the expected maximum Sharpe of
    ``n_trials`` unskilled strategies. All Sharpe ratios non-annualised (per period)."""
    x = np.asarray(pd.Series(returns).dropna(), float)
    n = len(x)
    if n < 20 or x.std(ddof=1) == 0:
        return {"dsr": float("nan")}
    sr = x.mean() / x.std(ddof=1)
    if var_sr is None:
        if trial_sharpes is not None and len(trial_sharpes) > 1:
            var_sr = float(np.var(np.asarray(trial_sharpes, float), ddof=1))
        else:
            var_sr = 1.0 / n  # asymptotic variance of SR estimator under null
    sr0 = expected_max_sharpe(n_trials, var_sr)
    g3 = stats.skew(x)
    g4 = stats.kurtosis(x, fisher=False)
    den = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr * sr))
    z = (sr - sr0) * math.sqrt(n - 1) / den
    return {"dsr": float(stats.norm.cdf(z)), "sr": float(sr), "sr0_expected_max": float(sr0),
            "n_trials": int(n_trials), "var_sr": float(var_sr), "n_obs": n}


def min_track_record_length(returns, sr_target: float = 0.0, alpha: float = 0.05) -> float:
    x = np.asarray(pd.Series(returns).dropna(), float)
    sr = x.mean() / x.std(ddof=1)
    if sr <= sr_target:
        return float("inf")
    g3 = stats.skew(x)
    g4 = stats.kurtosis(x, fisher=False)
    z = stats.norm.ppf(1 - alpha)
    return float(1 + (1 - g3 * sr + (g4 - 1) / 4 * sr * sr) * (z / (sr - sr_target)) ** 2)


# =========================================================================== purged CV
def purged_kfold(times_start: pd.Series, times_end: pd.Series, n_splits: int = 5,
                 embargo_frac: float = 0.01):
    """Yield (train_idx, test_idx) with purging of observations whose label horizon
    [start, end] overlaps the test period and an embargo after each test fold."""
    n = len(times_start)
    ts = np.asarray(pd.DatetimeIndex(times_start).as_unit("ns").asi8)
    te = np.asarray(pd.DatetimeIndex(times_end).as_unit("ns").asi8)
    folds = np.array_split(np.arange(n), n_splits)
    emb = int(n * embargo_frac)
    for f in folds:
        if len(f) == 0:
            continue
        t0, t1 = ts[f[0]], te[f].max()
        test = f
        overlap = (te >= t0) & (ts <= t1)
        after = np.zeros(n, bool)
        e_end = min(n, f[-1] + 1 + emb)
        after[f[-1] + 1:e_end] = True
        train = np.flatnonzero(~overlap & ~after)
        train = np.setdiff1d(train, test)
        yield train, test
