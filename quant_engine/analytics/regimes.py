"""Market regime detection.

* Rule-based causal regimes from trailing trend and volatility statistics
  (trend: up/down/sideways; vol: low/normal/high; shock: liquidity/news).
* Gaussian Hidden Markov Model on daily features (hmmlearn) - fitted on a
  training window only and then *filtered* forward (no smoothing look-ahead).
* Empirical Markov transition matrix of regimes.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from ..features.indicators import efficiency_ratio


def rule_regimes(daily: pd.DataFrame, trend_n: int = 50, vol_n: int = 20, vol_hist: int = 500) -> pd.DataFrame:
    """Causal regime labels from daily bars (columns open/high/low/close).

    trend: sign of the 50-day log-price slope if Kaufman efficiency ratio > 0.25,
           else 'sideways'.
    vol:   percentile of 20-day realised vol within the trailing ``vol_hist`` days
           (<30% low, >70% high).
    shock: |daily return| > 4 x trailing 60-day stdev (news / liquidity shock).
    All values at day t use data up to t's close; use .shift(1) to trade on day t+1.
    """
    c = daily["close"]
    lr = np.log(c).diff()
    slope = np.log(c).diff(trend_n) / trend_n
    er = efficiency_ratio(c, trend_n)
    trend = np.where(er > 0.25, np.where(slope > 0, "up", "down"), "sideways")
    trend = pd.Series(trend, index=c.index).where(er.notna())
    rv = lr.rolling(vol_n).std()
    pct = rv.rolling(vol_hist, min_periods=120).rank(pct=True)
    vol = pd.Series(np.where(pct < 0.3, "low", np.where(pct > 0.7, "high", "normal")), index=c.index).where(pct.notna())
    sd60 = lr.rolling(60).std().shift(1)
    shock = (lr.abs() > 4 * sd60)
    gap = (np.log(daily["open"] / c.shift(1))).abs() > 3 * sd60 if "open" in daily else pd.Series(False, index=c.index)
    return pd.DataFrame({"trend": trend, "vol": vol, "shock": shock | gap, "rv20": rv, "vol_pct": pct, "er": er})


def fit_hmm(features: pd.DataFrame, n_states: int = 3, train_end=None, seed: int = 0) -> dict:
    """Fit a Gaussian HMM on data before ``train_end`` and return *filtered* state
    probabilities for the whole sample (forward algorithm only => causal)."""
    from hmmlearn.hmm import GaussianHMM

    X = features.dropna()
    tr = X if train_end is None else X[X.index < train_end]
    mu, sd = tr.mean(), tr.std().replace(0, 1)
    Z = ((X - mu) / sd).to_numpy()
    Ztr = ((tr - mu) / sd).to_numpy()
    best = None
    for s in range(5):  # multiple restarts, keep best likelihood
        m = GaussianHMM(n_components=n_states, covariance_type="full", n_iter=300, random_state=seed + s)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(Ztr)
        ll = m.score(Ztr)
        if best is None or ll > best[0]:
            best = (ll, m)
    ll, m = best
    filt = _forward_filter(m, Z)
    # order states by mean of the first feature (e.g. volatility) for stable labels
    order = np.argsort(m.means_[:, 0])
    filt = filt[:, order]
    probs = pd.DataFrame(filt, index=X.index, columns=[f"state{i}" for i in range(n_states)])
    trans = m.transmat_[np.ix_(order, order)]
    means = (m.means_[order] * sd.to_numpy() + mu.to_numpy())
    return {"probs": probs, "state": probs.to_numpy().argmax(axis=1), "transmat": trans,
            "means": pd.DataFrame(means, columns=X.columns), "loglik": float(ll),
            "bic": float(-2 * ll * len(Ztr) + _n_params(n_states, X.shape[1]) * np.log(len(Ztr)))}


def _n_params(k: int, d: int) -> int:
    return k * (k - 1) + k * d + k * d * (d + 1) // 2 + (k - 1)


def _forward_filter(m, Z: np.ndarray) -> np.ndarray:
    """Filtered P(state_t | obs_1..t)."""
    from scipy.stats import multivariate_normal

    k = m.n_components
    B = np.column_stack([multivariate_normal(m.means_[i], m.covars_[i], allow_singular=True).logpdf(Z)
                         for i in range(k)])
    out = np.zeros((len(Z), k))
    alpha = np.log(m.startprob_ + 1e-300) + B[0]
    out[0] = np.exp(alpha - np.logaddexp.reduce(alpha))
    logA = np.log(m.transmat_ + 1e-300)
    for t in range(1, len(Z)):
        alpha = np.logaddexp.reduce(alpha[:, None] + logA, axis=0) + B[t]
        alpha -= np.logaddexp.reduce(alpha)
        out[t] = np.exp(alpha)
    return out


def markov_transition(labels: pd.Series) -> pd.DataFrame:
    s = pd.Series(labels).dropna().astype(str)
    a, b = s.iloc[:-1].to_numpy(), s.iloc[1:].to_numpy()
    tab = pd.crosstab(pd.Series(a, name="from"), pd.Series(b, name="to"))
    return tab.div(tab.sum(axis=1), axis=0)


def markov_return_chain(returns: pd.Series, n_states: int = 3) -> dict:
    """Discretise returns into terciles (thresholds from the first half only) and
    estimate the transition matrix and conditional next-period statistics."""
    r = pd.Series(returns).dropna()
    half = r.iloc[: len(r) // 2]
    qs = np.quantile(half, np.linspace(0, 1, n_states + 1)[1:-1])
    st = pd.Series(np.digitize(r, qs), index=r.index)
    T = markov_transition(st)
    nxt = r.shift(-1)
    cond = pd.DataFrame({"state": st, "next": nxt}).dropna().groupby("state")["next"].agg(
        ["mean", "std", "count", lambda x: (x > 0).mean()])
    cond.columns = ["mean_next", "std_next", "n", "p_up_next"]
    # chi-square test of independence (Markov(1) vs iid)
    from scipy.stats import chi2_contingency

    tab = pd.crosstab(st.iloc[:-1].to_numpy(), st.iloc[1:].to_numpy())
    chi2, p, _, _ = chi2_contingency(tab)
    return {"transmat": T, "conditional": cond, "chi2": float(chi2), "p_independence": float(p), "thresholds": qs.tolist()}
