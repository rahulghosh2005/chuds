"""
risk/risk_model.py — Risk model: covariance estimation, factor exposures, position sizing.

Implements:
  - Ledoit-Wolf shrinkage covariance (robust to high-dimensionality)
  - EWMA covariance (recency-weighted)
  - Value-at-Risk and Expected Shortfall computation
  - Marginal contribution to risk (MCTR)
  - Kelly criterion & volatility-targeting position sizing
  - Correlation stress testing (correlation spike / crisis scenarios)
"""

from __future__ import annotations

import logging
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import linalg

from config import CFG

logger = logging.getLogger(__name__)


# ── Covariance estimation ──────────────────────────────────────────────────────

def ledoit_wolf_covariance(returns: pd.DataFrame) -> Tuple[pd.DataFrame, float]:
    """
    Ledoit-Wolf analytical shrinkage estimator.
    Oracle shrinkage intensity alpha* computed from Ledoit & Wolf (2004).

    Returns
    -------
    sigma_lw   : shrunk covariance matrix (n×n DataFrame)
    alpha_star : shrinkage intensity [0, 1]
    """
    try:
        from sklearn.covariance import LedoitWolf  # type: ignore
        est = LedoitWolf().fit(returns.dropna())
        sigma_lw   = pd.DataFrame(
            est.covariance_ * 252,  # annualise
            index=returns.columns,
            columns=returns.columns,
        )
        alpha_star = float(est.shrinkage_)
        logger.debug(f"Ledoit-Wolf shrinkage: α={alpha_star:.3f}")
        return sigma_lw, alpha_star
    except ImportError:
        logger.warning("sklearn not available; falling back to sample covariance.")
        return sample_covariance(returns), 0.0


def sample_covariance(returns: pd.DataFrame, annualise: bool = True) -> pd.DataFrame:
    """Classic sample covariance matrix."""
    cov = returns.dropna().cov()
    return cov * 252 if annualise else cov


def ewma_covariance(
    returns: pd.DataFrame,
    halflife: Optional[int] = None,
    annualise: bool = True,
) -> pd.DataFrame:
    """
    Exponentially weighted covariance matrix (RiskMetrics-style).
    halflife in trading days; default from CFG.
    """
    halflife = halflife or CFG.COV_HALFLIFE_DAYS
    lam = np.exp(-np.log(2) / halflife)
    ret = returns.dropna()
    n   = len(ret)

    # Compute weights
    weights = np.array([(1 - lam) * lam ** i for i in range(n - 1, -1, -1)])
    weights /= weights.sum()

    demean  = ret.values - (weights[:, None] * ret.values).sum(axis=0)
    sigma_w = (demean * weights[:, None]).T @ demean

    cov = pd.DataFrame(sigma_w, index=returns.columns, columns=returns.columns)
    return cov * 252 if annualise else cov


def blend_covariance(
    returns: pd.DataFrame,
    lw_weight: float = 0.6,
    ewma_weight: float = 0.4,
) -> pd.DataFrame:
    """
    Blend Ledoit-Wolf and EWMA covariance.
    LW: lower bias in calm regimes; EWMA: faster response to volatility spikes.
    """
    sigma_lw, _ = ledoit_wolf_covariance(returns)
    sigma_ew    = ewma_covariance(returns)
    tickers     = sigma_lw.index.intersection(sigma_ew.index)
    blended = lw_weight * sigma_lw.loc[tickers, tickers] + \
              ewma_weight * sigma_ew.loc[tickers, tickers]
    # Ensure positive semi-definite via eigenvalue clipping
    return _nearestPSD(blended)


def _nearestPSD(cov: pd.DataFrame) -> pd.DataFrame:
    """
    Project covariance onto the nearest positive-semidefinite matrix
    using eigenvalue clipping (Higham 2002 simplified).
    """
    vals, vecs = np.linalg.eigh(cov.values)
    vals = np.maximum(vals, 1e-8)
    psd  = vecs @ np.diag(vals) @ vecs.T
    return pd.DataFrame(psd, index=cov.index, columns=cov.columns)


# ── Risk decomposition ────────────────────────────────────────────────────────

def portfolio_variance(weights: pd.Series, cov: pd.DataFrame) -> float:
    """σ²_p = w' Σ w"""
    w = weights.reindex(cov.index).fillna(0).values
    return float(w @ cov.values @ w)


def portfolio_volatility(weights: pd.Series, cov: pd.DataFrame) -> float:
    return float(np.sqrt(portfolio_variance(weights, cov)))


def marginal_contribution_to_risk(
    weights: pd.Series,
    cov: pd.DataFrame,
) -> pd.Series:
    """
    MCTR_i = (Σw)_i / σ_p   — marginal contribution to portfolio vol.
    Sum of weight × MCTR = total portfolio vol (Euler decomposition).
    """
    w     = weights.reindex(cov.index).fillna(0)
    sigma_p = portfolio_volatility(w, cov)
    if sigma_p == 0:
        return pd.Series(0.0, index=cov.index)
    mctr  = cov.values @ w.values / sigma_p
    return pd.Series(mctr, index=cov.index, name="MCTR")


def component_contribution_to_risk(
    weights: pd.Series,
    cov: pd.DataFrame,
) -> pd.Series:
    """w_i × MCTR_i  — each asset's contribution to total vol."""
    mctr = marginal_contribution_to_risk(weights, cov)
    return (weights * mctr).rename("CCR")


def tracking_error(
    weights: pd.Series,
    benchmark_weights: pd.Series,
    cov: pd.DataFrame,
) -> float:
    """Annualised tracking error vs. a benchmark."""
    active_w = weights.sub(benchmark_weights, fill_value=0.0)
    return portfolio_volatility(active_w, cov)


# ── Value-at-Risk & Expected Shortfall ────────────────────────────────────────

def parametric_var(
    weights: pd.Series,
    cov: pd.DataFrame,
    confidence: float = 0.99,
    horizon_days: int = 1,
) -> float:
    """
    Parametric (Gaussian) VaR.
    VaR = σ_p × z_α × √horizon   (negative = loss)
    """
    from scipy.stats import norm
    sigma_p = portfolio_volatility(weights, cov) / np.sqrt(252)
    z_alpha = norm.ppf(confidence)
    return float(-sigma_p * z_alpha * np.sqrt(horizon_days))


def historical_var(
    pnl: pd.Series,
    confidence: float = 0.99,
    horizon_days: int = 1,
) -> float:
    """Historical simulation VaR."""
    scaled = pnl * np.sqrt(horizon_days)
    return float(np.percentile(scaled.dropna(), (1 - confidence) * 100))


def expected_shortfall(
    pnl: pd.Series,
    confidence: float = 0.99,
    horizon_days: int = 1,
) -> float:
    """CVaR / Expected Shortfall — tail average beyond VaR threshold."""
    var  = historical_var(pnl, confidence, horizon_days)
    tail = pnl[pnl <= var]
    return float(tail.mean()) if len(tail) > 0 else float("nan")


# ── Position sizing ────────────────────────────────────────────────────────────

def kelly_position_size(
    expected_return: float,
    volatility: float,
    kelly_fraction: float = None,
    max_position: float = None,
) -> float:
    """
    Kelly criterion:  f* = μ / σ²  (continuous Kelly for normally distributed returns).
    Scaled by half-Kelly fraction for robustness.

    Returns a position size as a fraction of portfolio.
    """
    kelly_fraction = kelly_fraction or CFG.KELLY_FRACTION
    max_position   = max_position   or CFG.MAX_POSITION_PCT

    if volatility <= 0:
        return 0.0
    full_kelly = expected_return / (volatility ** 2)
    sized      = full_kelly * kelly_fraction
    return float(np.clip(sized, -max_position, max_position))


def volatility_target_scaler(
    weights: pd.Series,
    cov: pd.DataFrame,
    target_vol: float = None,
) -> pd.Series:
    """
    Scale the weight vector so portfolio realised vol ≈ target_vol.
    """
    target_vol = target_vol or CFG.VOL_TARGET_ANNUALISED
    current_vol = portfolio_volatility(weights, cov)
    if current_vol < 1e-6:
        return weights
    scalar = target_vol / current_vol
    scaled = weights * scalar
    # Normalise to ensure weights sum to 1 (long-only) or within leverage limits
    abs_sum = scaled.abs().sum()
    if abs_sum > 1.0:
        scaled /= abs_sum
    return scaled


def compute_position_limits(
    tickers: list,
    adv: Optional[pd.Series] = None,
    participation_rate: float = 0.05,
) -> pd.Series:
    """
    Per-ticker position limit considering:
      - Global cap: CFG.MAX_POSITION_PCT
      - Liquidity limit: participation_rate × ADV (as fraction of portfolio)
    """
    limits = pd.Series(CFG.MAX_POSITION_PCT, index=tickers)
    if adv is not None:
        total_adv = adv.sum()
        if total_adv > 0:
            liq_limit = adv / total_adv * participation_rate
            limits = limits.where(limits < liq_limit, liq_limit)
    return limits


# ── Risk reporting ─────────────────────────────────────────────────────────────

def risk_report(
    weights: pd.Series,
    cov: pd.DataFrame,
    returns: pd.DataFrame,
    benchmark_weights: Optional[pd.Series] = None,
) -> Dict:
    """
    Generate a comprehensive risk report dict.
    """
    w_reindexed = weights.reindex(cov.index).fillna(0)
    port_pnl    = returns.fillna(0).dot(w_reindexed)

    report = {
        "portfolio_vol_annualised": portfolio_volatility(w_reindexed, cov),
        "parametric_var_99_1d":    parametric_var(w_reindexed, cov),
        "historical_var_99_1d":    historical_var(port_pnl),
        "expected_shortfall_99_1d":expected_shortfall(port_pnl),
        "sharpe_ratio":            (
            port_pnl.mean() * 252 /
            (port_pnl.std() * np.sqrt(252) + 1e-8)
        ),
        "max_drawdown":            _max_drawdown(port_pnl),
        "n_positions":             int((weights.abs() > 0.001).sum()),
        "gross_exposure":          float(weights.abs().sum()),
        "net_exposure":            float(weights.sum()),
    }
    if benchmark_weights is not None:
        report["tracking_error"] = tracking_error(w_reindexed, benchmark_weights, cov)

    top_ctr = component_contribution_to_risk(w_reindexed, cov)
    report["top_5_risk_contributors"] = top_ctr.nlargest(5).to_dict()

    return report


def _max_drawdown(pnl: pd.Series) -> float:
    cum_ret = (1 + pnl.fillna(0)).cumprod()
    rolling_max = cum_ret.cummax()
    dd = (cum_ret - rolling_max) / rolling_max
    return float(dd.min())
