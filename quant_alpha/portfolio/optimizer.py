"""
portfolio/optimizer.py — Portfolio construction.

Three portfolio construction modes:

1. Mean-Variance (Markowitz):      max Sharpe ratio subject to constraints.
2. Risk Parity:                    equalise marginal risk contributions.
3. Black-Litterman with views:     Bayesian blend of CAPM prior + alpha model views.

All modes accept an alpha score vector and a covariance matrix, return a
weight vector subject to:
  - Max single-name weight: CFG.MAX_POSITION_PCT
  - Max sector weight: CFG.MAX_SECTOR_PCT
  - Long-only or long/short controlled by leverage parameter
  - Portfolio vol targeting via post-optimisation scaling
"""

from __future__ import annotations

import logging
from typing import Dict, Optional

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from config import CFG
from risk.risk_model import (
    blend_covariance,
    marginal_contribution_to_risk,
    portfolio_volatility,
    volatility_target_scaler,
)

logger = logging.getLogger(__name__)


# ── Utility ────────────────────────────────────────────────────────────────────

def _to_array(weights: dict | pd.Series | np.ndarray, tickers: list) -> np.ndarray:
    if isinstance(weights, (dict, pd.Series)):
        return pd.Series(weights).reindex(tickers).fillna(0).values
    return np.array(weights)


# ── Mean-Variance Optimiser ────────────────────────────────────────────────────

class MeanVarianceOptimiser:
    """
    Maximise the Sharpe ratio: max μ'w / sqrt(w'Σw)
    subject to:
        w ≥ 0            (long-only, or w ≥ -max_short for L/S)
        Σ w_i = 1        (fully invested)
        w_i ≤ max_pos    (single-name cap)
    """

    def __init__(
        self,
        max_position: float = None,
        long_only: bool = True,
        max_short: float = 0.05,
        l2_reg: float = 0.0,
    ):
        self.max_position = max_position or CFG.MAX_POSITION_PCT
        self.long_only    = long_only
        self.max_short    = max_short
        self.l2_reg       = l2_reg

    def optimise(
        self,
        alpha_scores: pd.Series,
        cov: pd.DataFrame,
        risk_free_rate: float = 0.05,
    ) -> pd.Series:
        tickers = cov.index.tolist()
        mu_vec  = alpha_scores.reindex(tickers).fillna(0).values
        sigma   = cov.values
        n       = len(tickers)

        def neg_sharpe(w: np.ndarray) -> float:
            port_return = mu_vec @ w - risk_free_rate / 252
            port_var    = w @ sigma @ w + 1e-10
            l2_penalty  = self.l2_reg * np.sum(w ** 2)
            return -(port_return / np.sqrt(port_var)) + l2_penalty

        def neg_sharpe_grad(w: np.ndarray) -> np.ndarray:
            """Analytical gradient for speed."""
            pr  = mu_vec @ w - risk_free_rate / 252
            pv  = w @ sigma @ w + 1e-10
            sv  = np.sqrt(pv)
            dpr = mu_vec
            dpv = 2 * sigma @ w
            return -(dpr * sv - pr * dpv / (2 * sv)) / pv + 2 * self.l2_reg * w

        lb = 0.0 if self.long_only else -self.max_short
        bounds      = [(lb, self.max_position)] * n
        constraints = [{"type": "eq", "fun": lambda w: w.sum() - 1.0}]

        # Multiple restarts to avoid local minima
        best_result = None
        best_val    = np.inf
        for seed in range(5):
            rng = np.random.default_rng(seed)
            w0  = rng.dirichlet(np.ones(n))
            res = minimize(
                neg_sharpe,
                w0,
                jac=neg_sharpe_grad,
                method="SLSQP",
                bounds=bounds,
                constraints=constraints,
                options={"maxiter": 500, "ftol": 1e-9},
            )
            if res.fun < best_val:
                best_val    = res.fun
                best_result = res

        w_opt = pd.Series(
            best_result.x if best_result and best_result.success else
            np.ones(n) / n,
            index=tickers,
        )
        logger.debug(
            f"MVO converged={best_result.success if best_result else False}  "
            f"Sharpe≈{-best_val:.3f}"
        )
        return w_opt


# ── Risk Parity Optimiser ──────────────────────────────────────────────────────

class RiskParityOptimiser:
    """
    Equal Risk Contribution (ERC): each asset contributes equally to portfolio vol.
    Solved via convex reformulation (Spinu 2013).
    """

    def optimise(self, cov: pd.DataFrame) -> pd.Series:
        tickers = cov.index.tolist()
        sigma   = cov.values
        n       = len(tickers)

        def risk_budget_objective(w: np.ndarray) -> float:
            """Minimise sum of (CCR_i - target)^2"""
            port_vol = np.sqrt(w @ sigma @ w + 1e-12)
            ccr      = (sigma @ w) * w / port_vol
            target   = port_vol / n
            return float(np.sum((ccr - target) ** 2))

        def risk_budget_grad(w: np.ndarray) -> np.ndarray:
            pv   = np.sqrt(w @ sigma @ w + 1e-12)
            Sw   = sigma @ w
            ccr  = Sw * w / pv
            target = pv / n
            res  = ccr - target
            d_ccr_dw = (np.diag(Sw + sigma @ w) * pv - Sw * w * (Sw / pv)) / (pv ** 2)
            return 2 * d_ccr_dw.T @ res

        w0      = np.ones(n) / n
        bounds  = [(1e-4, None)] * n
        constraints = [{"type": "eq", "fun": lambda w: w.sum() - 1.0}]

        res = minimize(
            risk_budget_objective,
            w0,
            jac=risk_budget_grad,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 1000, "ftol": 1e-12},
        )

        w_opt = pd.Series(res.x / res.x.sum(), index=tickers)
        logger.debug(f"Risk Parity obj={res.fun:.2e}  converged={res.success}")
        return w_opt


# ── Black-Litterman ────────────────────────────────────────────────────────────

class BlackLittermanOptimiser:
    """
    Black-Litterman portfolio construction.

    1. Reverse-engineer implied excess returns from market-cap weights (CAPM prior).
    2. Specify views from the alpha model: Q = P μ + ε,  ε ~ N(0, Ω).
    3. Posterior expected returns: E[r] = [(τΣ)^-1 + P'Ω^-1 P]^-1 [(τΣ)^-1 π + P'Ω^-1 Q]
    4. Construct MVO portfolio using posterior returns.

    Reference: He & Litterman (1999).
    """

    def __init__(self, tau: float = 0.05, delta: float = 2.5):
        self.tau   = tau    # uncertainty in prior (small ≈ tight prior)
        self.delta = delta  # risk-aversion parameter

    def _implied_returns(
        self,
        mkt_weights: pd.Series,
        cov: pd.DataFrame,
    ) -> pd.Series:
        """π = δ Σ w_mkt   (CAPM implied excess returns)"""
        w = mkt_weights.reindex(cov.index).fillna(0)
        return pd.Series(self.delta * cov.values @ w.values, index=cov.index)

    def optimise(
        self,
        alpha_scores: pd.Series,
        cov: pd.DataFrame,
        mkt_weights: Optional[pd.Series] = None,
        view_confidence: float = 0.5,
    ) -> pd.Series:
        tickers = cov.index.tolist()
        n       = len(tickers)

        if mkt_weights is None:
            mkt_weights = pd.Series(1.0 / n, index=tickers)

        # Prior implied returns
        pi = self._implied_returns(mkt_weights, cov)

        # Views: each ticker's alpha score is a 1-asset absolute view
        alpha = alpha_scores.reindex(tickers).fillna(0)
        alpha_view = alpha / (alpha.abs().max() + 1e-8) * 0.05  # scale to ~5% annualised

        # View matrix P (identity: each view is about one asset)
        P = np.eye(n)
        Q = alpha_view.values

        # Uncertainty matrix Ω — proportional to prior variance
        tau_sigma = self.tau * cov.values
        omega_diag = view_confidence * np.diag(P @ tau_sigma @ P.T)
        omega_diag = np.maximum(omega_diag, 1e-8)
        Omega_inv  = np.diag(1.0 / omega_diag)

        # BL posterior expected returns
        tau_sigma_inv = np.linalg.inv(tau_sigma + np.eye(n) * 1e-8)
        post_precision = tau_sigma_inv + P.T @ Omega_inv @ P
        post_mean_num  = tau_sigma_inv @ pi.values + P.T @ Omega_inv @ Q
        post_mean      = np.linalg.solve(post_precision, post_mean_num)

        bl_returns = pd.Series(post_mean, index=tickers)

        # Solve MVO with BL returns
        mvo = MeanVarianceOptimiser()
        return mvo.optimise(bl_returns, cov)


# ── Master portfolio builder ───────────────────────────────────────────────────

def build_portfolio(
    alpha_scores: pd.Series,
    returns: pd.DataFrame,
    method: str = "black_litterman",
    mkt_weights: Optional[pd.Series] = None,
    sector_map: Optional[Dict[str, str]] = None,
    vol_target: float = None,
    long_only: bool = True,
) -> pd.Series:
    """
    Master portfolio construction function.

    Parameters
    ----------
    alpha_scores : ticker → alpha score (z-scored)
    returns      : historical daily return panel for covariance
    method       : "mean_variance" | "risk_parity" | "black_litterman"
    mkt_weights  : market-cap weights (for BL prior); equal if None
    sector_map   : {ticker: sector} for sector concentration limits
    vol_target   : target annualised portfolio volatility
    long_only    : bool (long-short if False)

    Returns
    -------
    weights : pd.Series of portfolio weights summing to 1.
    """
    vol_target = vol_target or CFG.VOL_TARGET_ANNUALISED
    tickers    = alpha_scores.index.tolist()

    # Filter to tickers with sufficient history
    min_hist = CFG.MIN_HISTORY_DAYS
    valid    = [t for t in tickers if t in returns.columns and returns[t].dropna().shape[0] >= min_hist]

    if len(valid) < 2:
        logger.warning("Insufficient valid tickers; returning equal weight.")
        return pd.Series(1.0 / len(tickers), index=tickers)

    alpha   = alpha_scores.reindex(valid)
    ret_sub = returns[valid].dropna(how="all")
    cov     = blend_covariance(ret_sub)

    if method == "mean_variance":
        opt = MeanVarianceOptimiser(long_only=long_only)
        w   = opt.optimise(alpha, cov)

    elif method == "risk_parity":
        opt = RiskParityOptimiser()
        rp  = opt.optimise(cov)
        # Blend with alpha scores: 70% risk parity, 30% alpha tilt
        alpha_w = (alpha - alpha.min()) / (alpha.max() - alpha.min() + 1e-8)
        alpha_w /= alpha_w.sum()
        w = 0.7 * rp + 0.3 * alpha_w

    else:  # black_litterman (default)
        opt = BlackLittermanOptimiser()
        w   = opt.optimise(alpha, cov, mkt_weights)

    # Enforce position limits
    w = w.clip(0 if long_only else -CFG.MAX_POSITION_PCT, CFG.MAX_POSITION_PCT)
    if w.sum() > 0:
        w /= w.sum()

    # Enforce sector limits
    if sector_map:
        w = _enforce_sector_limits(w, sector_map)

    # Volatility targeting
    w = volatility_target_scaler(w, cov, vol_target)

    logger.info(
        f"Portfolio built ({method}): "
        f"n={int((w.abs() > 0.001).sum())}  "
        f"vol≈{portfolio_volatility(w, cov):.1%}  "
        f"top_name={w.abs().idxmax()}({w.abs().max():.1%})"
    )
    return w


def _enforce_sector_limits(
    weights: pd.Series,
    sector_map: Dict[str, str],
    max_sector: float = None,
) -> pd.Series:
    max_sector = max_sector or CFG.MAX_SECTOR_PCT
    w          = weights.copy()
    sector_w   = {}
    for ticker, sector in sector_map.items():
        sector_w[sector] = sector_w.get(sector, 0) + w.get(ticker, 0)

    for sector, total_w in sector_w.items():
        if total_w > max_sector:
            scale = max_sector / total_w
            for ticker, sec in sector_map.items():
                if sec == sector and ticker in w:
                    w[ticker] *= scale

    return w / w.sum() if w.sum() > 0 else w
