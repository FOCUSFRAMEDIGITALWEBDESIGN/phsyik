"""Bayesian estimators for trading statistics."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats


def beta_binomial(k: int, n: int, a0: float = 1.0, b0: float = 1.0, p_ref: float = 0.5) -> dict:
    """Posterior of a hit-rate with Beta(a0,b0) prior. Returns mean, 95% credible
    interval and P(p > p_ref)."""
    a, b = a0 + k, b0 + n - k
    post = stats.beta(a, b)
    return {"mean": float(a / (a + b)), "ci95": (float(post.ppf(0.025)), float(post.ppf(0.975))),
            "p_gt_ref": float(post.sf(p_ref)), "a": a, "b": b}


def normal_mean_posterior(x, mu0: float = 0.0, kappa0: float = 1.0, alpha0: float = 1.0, beta0: float | None = None) -> dict:
    """Normal-Inverse-Gamma conjugate posterior for the mean return.

    A sceptical prior centred at zero (kappa0 pseudo-observations) shrinks noisy
    in-sample means toward 0. Returns posterior mean, 95% credible interval and
    P(mu > 0)."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 2:
        return {}
    xbar, s2 = x.mean(), x.var(ddof=1)
    if beta0 is None:
        beta0 = s2  # weakly-informative scale
    kn = kappa0 + n
    mun = (kappa0 * mu0 + n * xbar) / kn
    an = alpha0 + n / 2
    bn = beta0 + 0.5 * (n - 1) * s2 + kappa0 * n * (xbar - mu0) ** 2 / (2 * kn)
    scale = math.sqrt(bn / (an * kn))
    t = stats.t(df=2 * an, loc=mun, scale=scale)
    return {"mean": float(mun), "ci95": (float(t.ppf(0.025)), float(t.ppf(0.975))), "p_gt_0": float(t.sf(0)),
            "n": n}


def bayes_factor_mean_zero(x, prior_scale: float | None = None) -> float:
    """BF10 for H1: mu ~ N(0, tau^2) vs H0: mu = 0 with known-variance approximation
    (Savage-Dickey). >3 moderate, >10 strong evidence for a non-zero mean."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 3:
        return float("nan")
    s2 = x.var(ddof=1)
    tau2 = (prior_scale ** 2) if prior_scale else s2 / 10  # prior on mean: a tenth of a sigma
    se2 = s2 / n
    m = x.mean()
    h0 = stats.norm.pdf(m, 0, math.sqrt(se2))
    h1 = stats.norm.pdf(m, 0, math.sqrt(se2 + tau2))
    return float(h1 / h0) if h0 > 0 else float("inf")
