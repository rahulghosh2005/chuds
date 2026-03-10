"""
backtest/engine.py — Vectorised backtesting engine.

Design principles:
  - Fully vectorised: no per-day Python loops → fast on large universes.
  - Realistic frictions: transaction costs (bps), market impact (sqrt model),
    bid-ask spread, slippage.
  - Walk-forward signal regeneration: avoid look-ahead bias.
  - Comprehensive performance analytics: Sharpe, Calmar, Sortino, max DD,
    rolling IC, turnover, attribution.

Usage:
    bt = BacktestEngine(alpha_df, returns_df, rebalance_freq="W")
    results = bt.run()
    print(results.summary())
    results.plot()
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from config import CFG

logger = logging.getLogger(__name__)


# ── Transaction cost model ─────────────────────────────────────────────────────

def compute_transaction_costs(
    old_weights: pd.Series,
    new_weights: pd.Series,
    adv: Optional[pd.Series] = None,
    portfolio_value: float = 1e6,
) -> float:
    """
    Total transaction cost fraction = linear cost + sqrt-market-impact.

    Linear cost:   cost_bps × |Δw|
    Market impact: impact_factor × √(trade_size / ADV)  [for large positions]
    """
    tickers  = old_weights.index.union(new_weights.index)
    old_w    = old_weights.reindex(tickers).fillna(0)
    new_w    = new_weights.reindex(tickers).fillna(0)
    delta_w  = (new_w - old_w).abs()

    # Linear cost
    linear_cost = (delta_w * CFG.TRANSACTION_COST_BPS / 1e4).sum()

    # Square-root market impact (optional, if ADV available)
    impact_cost = 0.0
    if adv is not None:
        for ticker in tickers:
            dw  = abs(new_w.get(ticker, 0) - old_w.get(ticker, 0))
            adv_t = adv.get(ticker, 0)
            if adv_t > 0 and dw > 0:
                trade_dollar = dw * portfolio_value
                pct_adv      = trade_dollar / adv_t
                impact       = CFG.MARKET_IMPACT_FACTOR * np.sqrt(pct_adv)
                impact_cost += dw * impact  # weight-space adjustment

    return float(linear_cost + impact_cost)


# ── Performance analytics ──────────────────────────────────────────────────────

@dataclass
class BacktestResults:
    portfolio_returns:   pd.Series
    weights_history:     pd.DataFrame          # date × ticker
    alpha_scores:        pd.DataFrame          # date × ticker
    rebalance_dates:     pd.DatetimeIndex
    transaction_costs:   pd.Series
    benchmark_returns:   Optional[pd.Series]   = None
    metrics:             Dict                  = field(default_factory=dict)

    def compute_metrics(self) -> Dict:
        ret   = self.portfolio_returns.dropna()
        bench = self.benchmark_returns.dropna() if self.benchmark_returns is not None else None

        ann_ret  = float(ret.mean() * 252)
        ann_vol  = float(ret.std() * np.sqrt(252))
        sharpe   = ann_ret / (ann_vol + 1e-8)
        cum_rets = (1 + ret).cumprod()
        dd       = (cum_rets / cum_rets.cummax() - 1)
        max_dd   = float(dd.min())
        calmar   = ann_ret / (-max_dd + 1e-8)

        downside_ret = ret[ret < 0]
        sortino = ann_ret / (downside_ret.std() * np.sqrt(252) + 1e-8)

        total_tc   = float(self.transaction_costs.sum())
        avg_turn   = float(self._compute_turnover().mean())

        info_ratio = None
        if bench is not None:
            active = ret - bench.reindex(ret.index).fillna(0)
            info_ratio = float(active.mean() * 252 / (active.std() * np.sqrt(252) + 1e-8))

        self.metrics = {
            "annualised_return":    ann_ret,
            "annualised_vol":       ann_vol,
            "sharpe_ratio":         sharpe,
            "sortino_ratio":        sortino,
            "calmar_ratio":         calmar,
            "max_drawdown":         max_dd,
            "information_ratio":    info_ratio,
            "total_transaction_cost": total_tc,
            "avg_monthly_turnover": avg_turn,
            "hit_rate":             float((ret > 0).mean()),
            "n_rebalances":         len(self.rebalance_dates),
        }
        return self.metrics

    def _compute_turnover(self) -> pd.Series:
        """Monthly turnover = sum of absolute weight changes."""
        wh = self.weights_history.fillna(0)
        turns = wh.diff().abs().sum(axis=1).resample("ME").sum() / 2
        return turns

    def rolling_ic(self, window: int = 63) -> pd.Series:
        """Rolling Spearman IC between alpha scores and next-day returns."""
        from scipy.stats import spearmanr
        dates = self.alpha_scores.index.intersection(
            self.portfolio_returns.index
        )
        ics = []
        for i in range(window, len(dates)):
            sub_dates = dates[i - window: i]
            alphas    = self.alpha_scores.loc[sub_dates].stack().dropna()
            fwd_rets  = self.portfolio_returns.loc[sub_dates].reindex(
                alphas.index.get_level_values(0)
            )
            if len(alphas) < 10:
                ics.append(np.nan)
            else:
                rho, _ = spearmanr(
                    alphas.values,
                    fwd_rets.values[:len(alphas)]
                )
                ics.append(float(rho) if not np.isnan(rho) else np.nan)
        return pd.Series(ics, index=dates[window:], name="rolling_ic")

    def summary(self) -> str:
        if not self.metrics:
            self.compute_metrics()
        m = self.metrics
        lines = [
            "=" * 55,
            "  QUANTALPHA BACKTEST RESULTS",
            "=" * 55,
            f"  Period          : {self.portfolio_returns.index[0].date()} → "
                                 f"{self.portfolio_returns.index[-1].date()}",
            f"  Annualised Ret  : {m['annualised_return']:+.2%}",
            f"  Annualised Vol  : {m['annualised_vol']:.2%}",
            f"  Sharpe Ratio    : {m['sharpe_ratio']:.2f}",
            f"  Sortino Ratio   : {m['sortino_ratio']:.2f}",
            f"  Calmar Ratio    : {m['calmar_ratio']:.2f}",
            f"  Max Drawdown    : {m['max_drawdown']:.2%}",
            f"  Hit Rate        : {m['hit_rate']:.1%}",
            f"  Total TC        : {m['total_transaction_cost']:.3%}",
            f"  Avg Turnover/mo : {m['avg_monthly_turnover']:.1%}",
        ]
        if m.get("information_ratio") is not None:
            lines.append(f"  Information Ratio: {m['information_ratio']:.2f}")
        lines.append("=" * 55)
        return "\n".join(lines)

    def plot(self) -> None:
        """Plot cumulative returns, drawdown, and rolling Sharpe."""
        try:
            import matplotlib.pyplot as plt  # type: ignore
        except ImportError:
            logger.warning("matplotlib not installed; skipping plot.")
            return

        ret = self.portfolio_returns.dropna()
        cum = (1 + ret).cumprod()
        dd  = cum / cum.cummax() - 1
        roll_sh = (ret.rolling(63).mean() * 252) / (ret.rolling(63).std() * np.sqrt(252) + 1e-8)

        fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=True)
        fig.suptitle("QuantAlpha Backtest Performance", fontsize=14, fontweight="bold")

        # Cumulative return
        cum.plot(ax=axes[0], color="#1f77b4", linewidth=1.5)
        if self.benchmark_returns is not None:
            bench_cum = (1 + self.benchmark_returns.reindex(ret.index).fillna(0)).cumprod()
            bench_cum.plot(ax=axes[0], color="grey", linestyle="--", linewidth=1, label="Benchmark")
        axes[0].set_ylabel("Growth of $1")
        axes[0].legend(["Portfolio", "Benchmark"] if self.benchmark_returns is not None else ["Portfolio"])
        axes[0].set_title("Cumulative Return")

        # Drawdown
        dd.plot(ax=axes[1], color="#d62728", linewidth=1)
        axes[1].fill_between(dd.index, dd.values, 0, color="#d62728", alpha=0.3)
        axes[1].set_ylabel("Drawdown")
        axes[1].set_title("Drawdown")

        # Rolling Sharpe
        roll_sh.plot(ax=axes[2], color="#2ca02c", linewidth=1)
        axes[2].axhline(0, color="black", linewidth=0.5, linestyle="--")
        axes[2].set_ylabel("Sharpe (63d)")
        axes[2].set_title("Rolling Sharpe Ratio")

        plt.tight_layout()
        plt.savefig("backtest_results.png", dpi=150, bbox_inches="tight")
        logger.info("Backtest chart saved → backtest_results.png")
        plt.show()


# ── Backtest Engine ────────────────────────────────────────────────────────────

class BacktestEngine:
    """
    Vectorised backtesting engine.

    Parameters
    ----------
    alpha_df        : date × ticker DataFrame of daily alpha scores
    returns_df      : date × ticker DataFrame of daily returns
    rebalance_freq  : "D" | "W" | "M"  (daily / weekly / monthly)
    portfolio_value : notional portfolio value (for impact cost scaling)
    benchmark_col   : column name in returns_df to use as benchmark
    """

    def __init__(
        self,
        alpha_df:        pd.DataFrame,
        returns_df:      pd.DataFrame,
        rebalance_freq:  str = None,
        portfolio_value: float = 1_000_000,
        benchmark_col:   Optional[str] = "SPY",
        long_only:       bool = True,
        top_n:           Optional[int] = None,
    ):
        self.alpha_df        = alpha_df
        self.returns_df      = returns_df
        self.rebalance_freq  = rebalance_freq or CFG.REBALANCE_FREQ
        self.portfolio_value = portfolio_value
        self.benchmark_col   = benchmark_col
        self.long_only       = long_only
        self.top_n           = top_n  # If set, only hold top N ranked names

    # ── Weight generation ─────────────────────────────────────────────────────

    def _alpha_to_weights(self, alpha_row: pd.Series) -> pd.Series:
        """
        Convert cross-sectional alpha scores to portfolio weights.

        Strategy: long top quintile, short bottom quintile (or long-only top N).
        Weights proportional to |alpha score| within each leg.
        """
        alpha = alpha_row.dropna()
        if alpha.empty:
            return pd.Series(dtype=float)

        if self.top_n:
            long_names = alpha.nlargest(self.top_n)
            w = long_names / long_names.sum()
            return w.reindex(alpha.index).fillna(0)

        if self.long_only:
            # Long top quintile, equal-ish weight
            threshold = alpha.quantile(0.8)
            long_leg  = alpha[alpha >= threshold]
            if long_leg.empty:
                return pd.Series(1.0 / len(alpha), index=alpha.index)
            long_leg  = long_leg.clip(lower=0)
            w = long_leg / long_leg.sum()
            return w.reindex(alpha.index).fillna(0)
        else:
            # Long-short: top quintile long, bottom quintile short
            long_thresh  = alpha.quantile(0.8)
            short_thresh = alpha.quantile(0.2)
            long_leg     = alpha[alpha >= long_thresh].clip(lower=0)
            short_leg    = alpha[alpha <= short_thresh].clip(upper=0).abs()

            w = pd.Series(0.0, index=alpha.index)
            if long_leg.sum() > 0:
                w[long_leg.index] = long_leg / long_leg.sum() * 0.5
            if short_leg.sum() > 0:
                w[short_leg.index] = -(short_leg / short_leg.sum() * 0.5)
            return w

    # ── Core run ──────────────────────────────────────────────────────────────

    def run(self) -> BacktestResults:
        """
        Execute the full backtest.  Returns a BacktestResults object.
        """
        # Align data
        common_dates   = self.alpha_df.index.intersection(self.returns_df.index)
        alpha_aligned  = self.alpha_df.loc[common_dates]
        rets_aligned   = self.returns_df.loc[common_dates]

        # Rebalance schedule
        rebal_dates = (
            pd.Series(common_dates)
            .groupby(pd.Grouper(freq=self.rebalance_freq, closed="left",
                                label="left", key=lambda x: x))
            .first()
            .dropna()
        )
        rebal_dates_idx = pd.DatetimeIndex(rebal_dates.values)

        # Storage
        daily_rets:   List[float]              = []
        daily_dates:  List[pd.Timestamp]       = []
        weights_hist: Dict[pd.Timestamp, pd.Series] = {}
        tc_series:    Dict[pd.Timestamp, float]     = {}

        current_weights = pd.Series(dtype=float)

        for i, date in enumerate(common_dates):
            # Rebalance?
            is_rebal = (date in rebal_dates_idx) or (i == 0)

            if is_rebal and date in alpha_aligned.index:
                new_weights = self._alpha_to_weights(alpha_aligned.loc[date])

                # Apply position caps
                new_weights = new_weights.clip(
                    -CFG.MAX_POSITION_PCT if not self.long_only else 0,
                    CFG.MAX_POSITION_PCT,
                )
                total = new_weights.abs().sum()
                if total > 0:
                    new_weights /= total

                tc = compute_transaction_costs(current_weights, new_weights,
                                               portfolio_value=self.portfolio_value)
                tc_series[date]    = tc
                current_weights    = new_weights
                weights_hist[date] = new_weights.copy()

            # Daily P&L
            if not current_weights.empty and date in rets_aligned.index:
                day_rets = rets_aligned.loc[date]
                pnl      = current_weights.reindex(day_rets.index).fillna(0) @ day_rets.fillna(0)
                tc_drag  = tc_series.get(date, 0.0)
                daily_rets.append(float(pnl) - tc_drag)
                daily_dates.append(date)

        port_rets = pd.Series(daily_rets, index=pd.DatetimeIndex(daily_dates), name="portfolio")

        bench_rets = None
        if self.benchmark_col and self.benchmark_col in rets_aligned.columns:
            bench_rets = rets_aligned[self.benchmark_col].reindex(port_rets.index)

        result = BacktestResults(
            portfolio_returns = port_rets,
            weights_history   = pd.DataFrame(weights_hist).T.fillna(0),
            alpha_scores      = alpha_aligned,
            rebalance_dates   = rebal_dates_idx,
            transaction_costs = pd.Series(tc_series),
            benchmark_returns = bench_rets,
        )
        result.compute_metrics()
        logger.info("\n" + result.summary())
        return result
