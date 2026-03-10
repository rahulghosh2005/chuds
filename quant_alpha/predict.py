"""
predict.py — CLI entry point for QuantAlpha.

Usage examples
--------------
# Run daily prediction with default settings
python predict.py

# Force model retrain + use risk-parity portfolio construction
python predict.py --retrain --portfolio risk_parity

# Backtest from 2022-01-01 to 2024-12-31
python predict.py --mode backtest --start 2022-01-01 --end 2024-12-31

# Export predictions to CSV
python predict.py --output predictions.csv

# Run on a custom ticker list
python predict.py --tickers AAPL MSFT GOOGL AMZN NVDA
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ── CLI argument parsing ───────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="QuantAlpha — Multi-asset alpha prediction system",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--mode",
        choices=["predict", "backtest", "train"],
        default="predict",
        help=(
            "predict  : Run daily alpha + portfolio (default)\n"
            "backtest : Historical performance simulation\n"
            "train    : (Re)train model only"
        ),
    )
    parser.add_argument(
        "--portfolio",
        choices=["black_litterman", "mean_variance", "risk_parity"],
        default="black_litterman",
        help="Portfolio construction method.",
    )
    parser.add_argument(
        "--start",
        default=None,
        help="Historical data start date (YYYY-MM-DD). Default: 3 years ago.",
    )
    parser.add_argument(
        "--end",
        default=None,
        help="End date for backtest mode (YYYY-MM-DD). Default: today.",
    )
    parser.add_argument(
        "--retrain",
        action="store_true",
        help="Force ML model retraining even if cached model exists.",
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=None,
        help="Override ticker universe (e.g. AAPL MSFT GOOGL).",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=None,
        help="Only include top-N ranked stocks in predictions.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Save predictions to CSV at this path.",
    )
    parser.add_argument(
        "--risk-report",
        action="store_true",
        default=True,
        help="Print detailed risk report (default: True).",
    )
    parser.add_argument(
        "--plot",
        action="store_true",
        help="Show backtest performance plots.",
    )
    parser.add_argument(
        "--skip-news",
        action="store_true",
        help="Skip news sentiment (faster, no API key needed).",
    )
    parser.add_argument(
        "--skip-social",
        action="store_true",
        help="Skip Reddit sentiment.",
    )
    parser.add_argument(
        "--skip-macro",
        action="store_true",
        help="Skip FRED macro data.",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable DEBUG-level logging.",
    )
    return parser.parse_args()


# ── Prediction mode ────────────────────────────────────────────────────────────

def run_predict(args) -> pd.DataFrame:
    """Execute daily alpha prediction and portfolio construction."""
    from pipeline import AlphaPipeline

    skip_steps = []
    if args.skip_news:   skip_steps.append(2)
    if args.skip_social: skip_steps.append(3)
    if args.skip_macro:  skip_steps.append(4)

    pipeline = AlphaPipeline(
        tickers    = args.tickers,
        start_date = args.start,
        retrain    = args.retrain,
        verbose    = args.verbose,
    )

    alpha_scores, portfolio_w, risk_rpt = pipeline.run(
        portfolio_method = args.portfolio,
        skip_steps       = skip_steps,
    )

    # ── Format output table ────────────────────────────────────────────────────
    output_df = pd.DataFrame({
        "alpha_score":   alpha_scores,
        "portfolio_weight": portfolio_w.reindex(alpha_scores.index).fillna(0),
    }).sort_values("alpha_score", ascending=False)

    # Add signal breakdown
    if pipeline.news_scores is not None:
        output_df["news_sentiment"] = pipeline.news_scores.reindex(output_df.index)
    if pipeline.social_df is not None and "social_composite" in pipeline.social_df.columns:
        output_df["social_signal"] = pipeline.social_df["social_composite"].reindex(output_df.index)

    output_df["signal"] = output_df["alpha_score"].apply(
        lambda x: "STRONG BUY" if x > 1.5 else
                  "BUY"        if x > 0.5 else
                  "NEUTRAL"    if x > -0.5 else
                  "SELL"       if x > -1.5 else
                  "STRONG SELL"
    )

    # ── Print results ──────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  QUANTALPHA DAILY PREDICTIONS")
    print("=" * 70)
    print(f"\n  Portfolio construction: {args.portfolio.upper()}")
    print(f"  Macro regime: {pipeline.macro_regime or 'N/A'}")
    print(f"\n{'Ticker':<12} {'Alpha':>8} {'Weight':>8} {'News':>8} {'Social':>8} {'Signal'}")
    print("-" * 70)

    for ticker, row in output_df.head(args.top_n or 30).iterrows():
        news    = f"{row.get('news_sentiment', float('nan')):+.2f}" if not pd.isna(row.get('news_sentiment', float('nan'))) else "  N/A"
        social  = f"{row.get('social_signal', float('nan')):+.2f}" if not pd.isna(row.get('social_signal', float('nan'))) else "  N/A"
        weight_str = f"{row['portfolio_weight']:.1%}" if row['portfolio_weight'] > 0.001 else "   —"
        sig_str    = row['signal']
        print(
            f"  {ticker:<10} {row['alpha_score']:+8.3f} {weight_str:>8}  "
            f"{news:>6}  {social:>6}  {sig_str}"
        )

    if args.risk_report and risk_rpt:
        print("\n── Risk Summary ──────────────────────────────────────────────────────")
        print(f"  Portfolio Vol (ann): {risk_rpt.get('portfolio_vol_annualised', 0):.1%}")
        print(f"  Parametric VaR 99%: {risk_rpt.get('parametric_var_99_1d', 0):.2%}  (1d)")
        print(f"  Expected Shortfall: {risk_rpt.get('expected_shortfall_99_1d', 0):.2%}")
        print(f"  Gross Exposure    : {risk_rpt.get('gross_exposure', 0):.1%}")
        print(f"  Active Positions  : {risk_rpt.get('n_positions', 0)}")

    if args.output:
        output_df.to_csv(args.output)
        print(f"\n  Predictions saved → {args.output}")

    return output_df


# ── Backtest mode ──────────────────────────────────────────────────────────────

def run_backtest(args) -> None:
    """Run historical backtest and print performance report."""
    from config import CFG
    from data.market_data import get_close_panel, get_returns
    from signals.composite import load_model
    from backtest.engine import BacktestEngine
    from pipeline import AlphaPipeline

    start = args.start or CFG.BACKTEST_START
    end   = args.end   or CFG.BACKTEST_END

    print(f"\nRunning backtest: {start} → {end} …")

    # Build a historical alpha panel by re-running the pipeline in "data only" mode
    # and using the stored model to score.  In a production system this would be
    # a full walk-forward re-run; here we simplify by loading one trained model
    # and scoring the full history (accept slight forward-bias, clearly flagged).

    print("  Loading market data …")
    tickers = args.tickers or CFG.ALL_TICKERS
    closes  = get_close_panel(tickers, start=start, end=end)
    returns = get_returns(closes)

    # Try to load a pre-trained model
    model_payload = load_model()

    if model_payload is None:
        print("  No trained model found. Run --mode train first, or use --retrain.")
        print("  Falling back to simple momentum alpha for demonstration.")
        # Simple 63-day momentum as a demo alpha
        from signals.technical import momentum
        mom_dict = momentum(returns, windows=(63,))
        alpha_df = mom_dict["mom_63d"]
    else:
        model, feature_cols = model_payload
        print(f"  Model loaded: {len(feature_cols)} features")
        print("  NOTE: Using a single trained model scored on full history.")
        print("        For production, use walk-forward re-training.")
        # We only have market data here; compute technical factors only
        from signals.technical import compute_all_technical_factors
        tech_panel = compute_all_technical_factors(closes, returns)

        # Score each date
        dates = returns.index
        alpha_rows = {}
        for date in dates:
            if date not in tech_panel.index.get_level_values("date"):
                continue
            today_X = tech_panel.loc[date].reindex(columns=feature_cols).fillna(0)
            if today_X.empty:
                continue
            try:
                preds = model.predict(today_X.values)
                alpha_rows[date] = pd.Series(preds, index=today_X.index)
            except Exception:
                pass

        alpha_df = pd.DataFrame(alpha_rows).T
        alpha_df.index = pd.to_datetime(alpha_df.index)

    engine = BacktestEngine(
        alpha_df       = alpha_df,
        returns_df     = returns,
        rebalance_freq = args.portfolio if args.portfolio == "W" else "W",
        benchmark_col  = "SPY",
        top_n          = args.top_n or 20,
    )

    results = engine.run()
    print(results.summary())

    if args.plot:
        results.plot()


# ── Train mode ─────────────────────────────────────────────────────────────────

def run_train(args) -> None:
    """Force a full model retrain."""
    from pipeline import AlphaPipeline
    pipe = AlphaPipeline(
        tickers    = args.tickers,
        start_date = args.start,
        retrain    = True,
        verbose    = args.verbose,
    )
    skip = []
    if args.skip_news:   skip.append(2)
    if args.skip_social: skip.append(3)
    if args.skip_macro:  skip.append(4)
    # Run through model training; skip portfolio steps
    pipe.step_market_data()
    if 2 not in skip: pipe.step_news_sentiment()
    if 3 not in skip: pipe.step_social_sentiment()
    if 4 not in skip: pipe.step_macro()
    pipe.step_technical()
    pipe.step_feature_matrix()
    pipe.step_model()
    print("Training complete.")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(asctime)s │ %(levelname)s │ %(message)s",
    )

    if args.mode == "predict":
        run_predict(args)
    elif args.mode == "backtest":
        run_backtest(args)
    elif args.mode == "train":
        run_train(args)


if __name__ == "__main__":
    main()
