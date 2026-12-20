"""Time-series diagnostics, regression and stochastic-process models.

Each function returns plain dicts so results can be logged and served as JSON.
Methods are applied only where their assumptions are checked (e.g. OU fits are
reported together with a stationarity test; GARCH with standardized-residual
diagnostics).
"""
from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
from scipy import stats


# --------------------------------------------------------------------------- stationarity / dependence
def adf_kpss(x) -> dict:
    from statsmodels.tsa.stattools import adfuller, kpss

    x = pd.Series(x).dropna().to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        adf = adfuller(x, autolag="AIC")
        kp = kpss(x, regression="c", nlags="auto")
    return {"adf_stat": float(adf[0]), "adf_p": float(adf[1]), "kpss_stat": float(kp[0]), "kpss_p": float(kp[1]),
            "stationary": bool(adf[1] < 0.05 and kp[1] > 0.05)}


def ljung_box(x, lags=(1, 5, 10, 20)) -> dict:
    from statsmodels.stats.diagnostic import acorr_ljungbox

    x = pd.Series(x).dropna()
    lb = acorr_ljungbox(x, lags=list(lags), return_df=True)
    return {int(k): {"stat": float(r.lb_stat), "p": float(r.lb_pvalue)} for k, r in lb.iterrows()}


def autocorr(x, nlags: int = 20) -> dict:
    from statsmodels.tsa.stattools import acf

    x = pd.Series(x).dropna().to_numpy()
    a, ci = acf(x, nlags=nlags, alpha=0.05, fft=True)
    return {"acf": a[1:].tolist(), "band": float(1.96 / math.sqrt(len(x)))}


def variance_ratio(r, q: int) -> dict:
    """Lo-MacKinlay (1988) variance ratio with heteroskedasticity-robust z-stat.
    VR>1: positive autocorrelation (trend), VR<1: mean reversion."""
    r = np.asarray(pd.Series(r).dropna(), float)
    n = len(r)
    mu = r.mean()
    var1 = np.sum((r - mu) ** 2) / (n - 1)
    rq = np.convolve(r, np.ones(q), "valid")
    m = q * (n - q + 1) * (1 - q / n)
    varq = np.sum((rq - q * mu) ** 2) / m
    vr = varq / var1
    # heteroskedasticity-consistent asymptotic variance
    d = (r - mu) ** 2
    theta = 0.0
    for j in range(1, q):
        delta = np.sum(d[j:] * d[:-j]) / (np.sum(d) ** 2) * n
        theta += (2 * (q - j) / q) ** 2 * delta
    z = math.sqrt(n) * (vr - 1) / math.sqrt(theta) if theta > 0 else 0.0
    return {"q": q, "vr": float(vr), "z": float(z), "p": float(2 * stats.norm.sf(abs(z)))}


def hurst_exponent(x, min_lag: int = 2, max_lag: int = 100) -> float:
    """Hurst exponent of a price (log) series via the scaling of lagged differences."""
    x = np.asarray(pd.Series(x).dropna(), float)
    lags = np.unique(np.logspace(np.log10(min_lag), np.log10(min(max_lag, len(x) // 4)), 20).astype(int))
    tau = [np.std(x[l:] - x[:-l]) for l in lags]
    slope = np.polyfit(np.log(lags), np.log(tau), 1)[0]
    return float(slope)


# --------------------------------------------------------------------------- regression
def ols_hac(y, X, lags: int = 5) -> dict:
    import statsmodels.api as sm

    df = pd.concat([pd.Series(y, name="y"), pd.DataFrame(X)], axis=1).dropna()
    yy = df["y"]
    XX = sm.add_constant(df.drop(columns="y"))
    m = sm.OLS(yy, XX).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {"params": m.params.to_dict(), "tvalues": m.tvalues.to_dict(), "pvalues": m.pvalues.to_dict(),
            "r2": float(m.rsquared), "n": int(m.nobs)}


# --------------------------------------------------------------------------- volatility models
def fit_garch(returns, kind: str = "GARCH", dist: str = "t") -> dict:
    """GARCH(1,1) / EGARCH(1,1) / GJR-GARCH(1,1,1) on percentage returns (arch package)."""
    from arch import arch_model

    r = pd.Series(returns).dropna() * 100
    if kind == "EGARCH":
        am = arch_model(r, vol="EGARCH", p=1, o=1, q=1, dist=dist, mean="Constant")
    elif kind == "GJR":
        am = arch_model(r, vol="GARCH", p=1, o=1, q=1, dist=dist, mean="Constant")
    else:
        am = arch_model(r, vol="GARCH", p=1, q=1, dist=dist, mean="Constant")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = am.fit(disp="off")
    std_resid = res.std_resid.dropna()
    lb = ljung_box(std_resid ** 2, lags=(10,))
    params = res.params.to_dict()
    persistence = None
    if kind == "GARCH":
        persistence = params.get("alpha[1]", 0) + params.get("beta[1]", 0)
    elif kind == "GJR":
        persistence = params.get("alpha[1]", 0) + params.get("beta[1]", 0) + 0.5 * params.get("gamma[1]", 0)
    elif kind == "EGARCH":
        persistence = params.get("beta[1]")
    fc = res.forecast(horizon=5, reindex=False)
    return {"kind": kind, "params": params, "aic": float(res.aic), "bic": float(res.bic),
            "loglik": float(res.loglikelihood), "persistence": persistence,
            "half_life": (math.log(0.5) / math.log(persistence)) if persistence and 0 < persistence < 1 else None,
            "lb_sq_resid_p10": lb[10]["p"],
            "cond_vol_last": float(res.conditional_volatility.iloc[-1]) / 100,
            "forecast_vol_5": (np.sqrt(fc.variance.iloc[-1].to_numpy()) / 100).tolist(),
            "cond_vol": (res.conditional_volatility / 100)}


def compare_vol_models(returns) -> dict:
    out = {}
    for k in ("GARCH", "GJR", "EGARCH"):
        try:
            f = fit_garch(returns, k)
            f.pop("cond_vol")
            out[k] = f
        except Exception as exc:  # pragma: no cover
            out[k] = {"error": str(exc)}
    best = min((k for k in out if "aic" in out[k]), key=lambda k: out[k]["aic"], default=None)
    return {"models": out, "best_by_aic": best}


# --------------------------------------------------------------------------- Ornstein-Uhlenbeck
def fit_ou(x, dt: float = 1.0) -> dict:
    """Exact discretisation MLE of dX = theta(mu - X)dt + sigma dW via AR(1):
    X_{t+1} = a + b X_t + e,  b = exp(-theta dt)."""
    x = np.asarray(pd.Series(x).dropna(), float)
    if len(x) < 30:
        return {}
    x0, x1 = x[:-1], x[1:]
    b, a = np.polyfit(x0, x1, 1)
    resid = x1 - (a + b * x0)
    se_b = math.sqrt(np.sum(resid ** 2) / (len(x0) - 2) / np.sum((x0 - x0.mean()) ** 2))
    out = {"b": float(b), "a": float(a), "t_b_minus_1": float((b - 1) / se_b)}
    if 0 < b < 1:
        theta = -math.log(b) / dt
        mu = a / (1 - b)
        sig_e = resid.std(ddof=2)
        sigma = sig_e * math.sqrt(2 * theta / (1 - b ** 2))
        out.update(theta=theta, mu=float(mu), sigma=float(sigma), half_life=float(math.log(2) / theta),
                   sigma_eq=float(sigma / math.sqrt(2 * theta)))
    else:
        out.update(theta=None, half_life=None, note="no mean reversion (b outside (0,1))")
    return out


# --------------------------------------------------------------------------- Kalman filter
def kalman_local_level(y, q: float | None = None, r: float | None = None) -> dict:
    """Local-level model y_t = mu_t + eps, mu_t = mu_{t-1} + eta. Noise variances
    estimated by MLE (statsmodels UnobservedComponents) unless given."""
    y = pd.Series(y).dropna()
    if q is None or r is None:
        import statsmodels.api as sm

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = sm.tsa.UnobservedComponents(y.to_numpy(), level="llevel").fit(disp=False)
        r, q = float(m.params[0]), float(m.params[1])
    mu = np.empty(len(y))
    P = np.empty(len(y))
    m_, p_ = y.iloc[0], r
    for t, v in enumerate(y.to_numpy()):
        p_pred = p_ + q
        k = p_pred / (p_pred + r)
        m_ = m_ + k * (v - m_)
        p_ = (1 - k) * p_pred
        mu[t], P[t] = m_, p_
    return {"level": pd.Series(mu, index=y.index), "var": pd.Series(P, index=y.index), "q": q, "r": r,
            "signal_to_noise": q / r if r else None}


def kalman_hedge_ratio(y, x, delta: float = 1e-5, r: float = 1e-3) -> pd.DataFrame:
    """Time-varying regression y_t = alpha_t + beta_t x_t + e_t with random-walk
    coefficients (filtered, causal)."""
    y = np.asarray(y, float)
    x = np.asarray(x, float)
    n = len(y)
    theta = np.zeros(2)
    P = np.eye(2)
    Q = delta / (1 - delta) * np.eye(2)
    out = np.zeros((n, 4))
    for t in range(n):
        F = np.array([1.0, x[t]])
        P = P + Q
        yhat = F @ theta
        S = F @ P @ F + r
        e = y[t] - yhat
        K = P @ F / S
        out[t] = [theta[0], theta[1], e, S]  # prior estimates (causal for trading at t)
        theta = theta + K * e
        P = P - np.outer(K, F) @ P
    return pd.DataFrame(out, columns=["alpha", "beta", "innovation", "innov_var"])


# --------------------------------------------------------------------------- Fourier
def periodogram_cycles(x, top: int = 5, detrend: bool = True) -> dict:
    """Dominant periodicities with Fisher's g-test for the largest peak."""
    from scipy.signal import periodogram

    x = np.asarray(pd.Series(x).dropna(), float)
    if detrend:
        x = x - np.polyval(np.polyfit(np.arange(len(x)), x, 1), np.arange(len(x)))
    f, p = periodogram(x)
    f, p = f[1:], p[1:]
    order = np.argsort(p)[::-1][:top]
    g = p.max() / p.sum()
    m = len(p)
    # Fisher (1929) exact p-value approximation for the max periodogram ordinate
    pval = min(1.0, m * (1 - g) ** (m - 1))
    return {"periods": (1 / f[order]).tolist(), "power_share": (p[order] / p.sum()).tolist(),
            "fisher_g": float(g), "fisher_p": float(pval)}


# --------------------------------------------------------------------------- Extreme value theory
def evt_pot(returns, tail: str = "left", threshold_q: float = 0.95) -> dict:
    """Peaks-over-threshold with a Generalized Pareto fit (McNeil & Frey 2000 style,
    unconditional). Returns tail index, VaR and ES at 99% / 99.9%."""
    x = np.asarray(pd.Series(returns).dropna(), float)
    losses = -x if tail == "left" else x
    u = np.quantile(losses, threshold_q)
    exc = losses[losses > u] - u
    if len(exc) < 30:
        return {"n_exceed": int(len(exc))}
    xi, loc, beta = stats.genpareto.fit(exc, floc=0)
    n, nu = len(losses), len(exc)
    out = {"threshold": float(u), "n_exceed": int(nu), "xi": float(xi), "beta": float(beta)}
    for q in (0.99, 0.999):
        if abs(xi) > 1e-9:
            var = u + beta / xi * (((n / nu) * (1 - q)) ** (-xi) - 1)
        else:
            var = u - beta * math.log((n / nu) * (1 - q))
        es = (var + beta - xi * u) / (1 - xi) if xi < 1 else float("inf")
        out[f"var_{q}"] = float(var)
        out[f"es_{q}"] = float(es)
    # Hill estimator on the same tail for comparison
    srt = np.sort(losses)[::-1][: nu + 1]
    srt = srt[srt > 0]
    if len(srt) > 10:
        out["hill_xi"] = float(np.mean(np.log(srt[:-1] / srt[-1])))
    return out


# --------------------------------------------------------------------------- information theory
def mutual_information(x, y, n_perm: int = 200, seed: int = 0, n_neighbors: int = 5) -> dict:
    """kNN mutual information (Kraskov et al. 2004 estimator via scikit-learn) with a
    permutation test for significance."""
    from sklearn.feature_selection import mutual_info_regression

    df = pd.concat([pd.Series(x), pd.Series(y)], axis=1).dropna()
    if len(df) > 20000:
        df = df.sample(20000, random_state=seed)
    X = df.iloc[:, [0]].to_numpy()
    Y = df.iloc[:, 1].to_numpy()
    mi = float(mutual_info_regression(X, Y, n_neighbors=n_neighbors, random_state=seed)[0])
    rng = np.random.default_rng(seed)
    null = np.array([mutual_info_regression(X, rng.permutation(Y), n_neighbors=n_neighbors,
                                            random_state=seed)[0] for _ in range(n_perm)])
    return {"mi": mi, "null_mean": float(null.mean()), "p": float((np.sum(null >= mi) + 1) / (n_perm + 1)),
            "n": int(len(df))}


# --------------------------------------------------------------------------- change points
def change_points(x, method: str = "pelt", penalty: float | None = None, min_size: int = 20) -> dict:
    """Change points in mean/variance of a series (ruptures PELT, Killick et al. 2012)."""
    import ruptures as rpt

    s = pd.Series(x).dropna()
    sig = s.to_numpy().reshape(-1, 1)
    if penalty is None:
        penalty = 3 * math.log(len(sig)) * np.var(sig)
    algo = rpt.Pelt(model="rbf" if method == "rbf" else "l2", min_size=min_size).fit(sig)
    bk = algo.predict(pen=penalty)
    bk = [b for b in bk if b < len(s)]
    return {"breakpoints": [str(s.index[b]) if hasattr(s.index, "dtype") else int(b) for b in bk],
            "n": len(bk), "penalty": float(penalty)}


def cusum_online(x, k: float = 0.5, h: float = 5.0) -> pd.Series:
    """Causal two-sided CUSUM on standardized data; returns +1/-1 at alarms (0 otherwise)."""
    s = pd.Series(x).dropna()
    z = (s - s.expanding(50).mean().shift(1)) / s.expanding(50).std().shift(1)
    gp = gn = 0.0
    out = np.zeros(len(z))
    for i, v in enumerate(z.to_numpy()):
        if not np.isfinite(v):
            continue
        gp = max(0.0, gp + v - k)
        gn = min(0.0, gn + v + k)
        if gp > h:
            out[i], gp = 1, 0.0
        elif gn < -h:
            out[i], gn = -1, 0.0
    return pd.Series(out, index=s.index)
