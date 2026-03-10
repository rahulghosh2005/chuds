"""
pipeline.py — Daily alpha generation pipeline orchestrator.

Execution order:
  1. Fetch/refresh market data (yfinance)
  2. Fetch/refresh news sentiment (NewsAPI + FinBERT)
  3. Fetch/refresh social sentiment (Reddit PRAW)
  4. Fetch/refresh macro data (FRED)
  5. Compute technical factors
  6. Assemble feature matrix
  7. Load or retrain the ML alpha model
  8. Generate today's alpha scores
  9. Construct portfolio weights
 10. Emit risk report + predictions

Designed to be run as a cron job or called from predict.py.
"""

from __future__ import annotations

import datetime
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

# ── Logging setup ──────────────────────────────────────────────────────────────

def _setup_logging(log_dir: str = "logs") -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().strftime("%Y-%m-%d")
    handlers = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(f"{log_dir}/pipeline_{today}.log"),
    ]
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
        handlers=handlers,
    )


# ── Imports (deferred to avoid circular at module level) ─────────────────────

from config import CFG

logger = logging.getLogger(__name__)


class AlphaPipeline:
    """
    End-to-end daily alpha generation pipeline.

    Parameters
    ----------
    tickers     : Override default universe
    start_date  : Historical data start (default: CFG.LOOKBACK_YEARS years ago)
    retrain     : Force model retraining (otherwise load from cache)
    verbose     : Increase logging verbosity
    """

    def __init__(
        self,
        tickers:    Optional[list] = None,
        start_date: Optional[str]  = None,
        retrain:    bool           = False,
        verbose:    bool           = False,
    ):
        self.tickers    = tickers or CFG.ALL_TICKERS
        self.retrain    = retrain
        self.verbose    = verbose

        if start_date is None:
            years_back  = CFG.LOOKBACK_YEARS
            self.start  = (
                datetime.date.today() - datetime.timedelta(days=365 * years_back)
            ).strftime("%Y-%m-%d")
        else:
            self.start = start_date

        if verbose:
            logging.getLogger().setLevel(logging.DEBUG)

        # State
        self.closes:        Optional[pd.DataFrame] = None
        self.returns:       Optional[pd.DataFrame] = None
        self.fwd_returns:   Optional[pd.DataFrame] = None
        self.ohlcv:         Optional[dict]         = None
        self.news_scores:   Optional[pd.Series]    = None
        self.social_df:     Optional[pd.DataFrame] = None
        self.macro_signals: Optional[pd.DataFrame] = None
        self.macro_regime:  Optional[str]          = None
        self.tech_panel:    Optional[pd.DataFrame] = None
        self.feature_X:     Optional[pd.DataFrame] = None
        self.alpha_scores:  Optional[pd.Series]    = None
        self.portfolio_w:   Optional[pd.Series]    = None
        self.model:         Optional[object]       = None
        self.feature_cols:  Optional[list]         = None

    # ── Step 1: Market data ────────────────────────────────────────────────────

    def step_market_data(self) -> None:
        logger.info("── STEP 1: Market Data ───────────────────────────")
        from data.market_data import load_universe_data
        self.closes, self.returns, self.fwd_returns, self.ohlcv = \
            load_universe_data(start=self.start)

    # ── Step 2: News sentiment ─────────────────────────────────────────────────

    def step_news_sentiment(self) -> None:
        logger.info("── STEP 2: News Sentiment ────────────────────────")
        from data.news_sentiment import batch_sentiment_scores
        self.news_scores = batch_sentiment_scores(
            self.tickers,
            lookback_days=CFG.NEWS_LOOKBACK_DAYS,
        )

    # ── Step 3: Social sentiment ───────────────────────────────────────────────

    def step_social_sentiment(self) -> None:
        logger.info("── STEP 3: Social / Reddit Sentiment ────────────")
        from data.social_sentiment import get_social_signals
        self.social_df = get_social_signals(self.tickers)

    # ── Step 4: Macro signals ──────────────────────────────────────────────────

    def step_macro(self) -> None:
        logger.info("── STEP 4: Macro Data ────────────────────────────")
        from data.macro_data import fetch_fred_series, compute_macro_signals, \
                                    MacroRegimeClassifier
        macro_raw           = fetch_fred_series(start=self.start)
        self.macro_signals  = compute_macro_signals(macro_raw)
        if not self.macro_signals.empty:
            clf = MacroRegimeClassifier()
            _, self.macro_regime = clf.classify(self.macro_signals.iloc[-1])
            logger.info(f"  Current regime: {self.macro_regime}")

    # ── Step 5: Technical factors ──────────────────────────────────────────────

    def step_technical(self) -> None:
        logger.info("── STEP 5: Technical Factors ─────────────────────")
        from signals.technical import compute_all_technical_factors

        # Extract OHLCV panels
        def _panel(key: str) -> Optional[pd.DataFrame]:
            data = {}
            for t, df in (self.ohlcv or {}).items():
                if key in df.columns:
                    data[t] = df[key]
            return pd.DataFrame(data) if data else None

        high_panel   = _panel("High")
        low_panel    = _panel("Low")
        open_panel   = _panel("Open")
        volume_panel = _panel("Volume")

        self.tech_panel = compute_all_technical_factors(
            close  = self.closes,
            returns= self.returns,
            high   = high_panel,
            low    = low_panel,
            open_  = open_panel,
            volume = volume_panel,
        )

    # ── Step 6: Feature matrix ─────────────────────────────────────────────────

    def step_feature_matrix(self) -> None:
        logger.info("── STEP 6: Feature Matrix Assembly ───────────────")
        from signals.composite import build_feature_matrix

        # News scores as a wide date × ticker panel if possible;
        # otherwise use the latest snapshot broadcast to all dates
        news_input = None
        if self.news_scores is not None:
            news_input = self.news_scores  # Series indexed by ticker

        self.feature_X, _ = build_feature_matrix(
            technical_panel = self.tech_panel,
            news_scores     = news_input,
            social_df       = self.social_df,
            macro_signals   = self.macro_signals,
            macro_regime    = self.macro_regime,
            forward_returns = self.fwd_returns,
        )
        logger.info(
            f"  Feature matrix: {self.feature_X.shape[0]} rows × "
            f"{self.feature_X.shape[1]} cols"
        )

    # ── Step 7: Train / load model ─────────────────────────────────────────────

    def step_model(self) -> None:
        logger.info("── STEP 7: Alpha Model ───────────────────────────")
        from signals.composite import load_model, train_alpha_model, build_feature_matrix

        if not self.retrain:
            cached = load_model()
            if cached is not None:
                self.model, self.feature_cols = cached
                logger.info("  Loaded model from cache.")
                return

        logger.info("  Training new model …")
        # Rebuild feature matrix with targets for training
        _, y = build_feature_matrix(
            technical_panel = self.tech_panel,
            news_scores     = self.news_scores,
            social_df       = self.social_df,
            macro_signals   = self.macro_signals,
            macro_regime    = self.macro_regime,
            forward_returns = self.fwd_returns,
        )

        if y is None or y.dropna().empty:
            logger.error("  No training targets available; skipping training.")
            return

        X_train = self.feature_X.loc[y.dropna().index]
        y_train = y.dropna()

        self.model, metrics = train_alpha_model(X_train, y_train)
        self.feature_cols   = list(X_train.columns)
        logger.info(f"  Model metrics: {metrics}")

    # ── Step 8: Alpha scores ───────────────────────────────────────────────────

    def step_alpha_scores(self) -> None:
        logger.info("── STEP 8: Alpha Score Generation ───────────────")
        from signals.composite import (
            predict_alpha_scores,
            weighted_signal_blend,
        )
        from data.macro_data import get_regime_tilts

        # Latest-date feature row
        latest_date  = self.feature_X.index.get_level_values("date").max()
        today_X      = self.feature_X.loc[latest_date]  # ticker × features

        if self.model is not None and self.feature_cols is not None:
            tilts = get_regime_tilts(self.macro_regime or "RISK_ON")
            self.alpha_scores = predict_alpha_scores(
                today_X,
                model        = self.model,
                feature_cols = self.feature_cols,
                macro_regime = self.macro_regime,
                regime_tilts = tilts,
            )
        else:
            # Fallback: weighted signal blend
            logger.warning("  No ML model — using weighted blend fallback.")
            tech_score = today_X.mean(axis=1).fillna(0)
            news_score = self.news_scores.reindex(today_X.index).fillna(0) \
                         if self.news_scores is not None else pd.Series(0.0, index=today_X.index)
            social_score = self.social_df["social_composite"].reindex(today_X.index).fillna(0) \
                           if self.social_df is not None else pd.Series(0.0, index=today_X.index)
            macro_score = float(
                self.macro_signals.iloc[-1].get("risk_appetite_score", 0)
            ) if self.macro_signals is not None else 0.0

            self.alpha_scores = weighted_signal_blend(
                tech_score, news_score, macro_score, social_score
            )

        logger.info(
            f"  Top 5 buys:  {list(self.alpha_scores.head(5).index)}\n"
            f"  Top 5 sells: {list(self.alpha_scores.tail(5).index)}"
        )

    # ── Step 9: Portfolio construction ────────────────────────────────────────

    def step_portfolio(self, method: str = "black_litterman") -> None:
        logger.info("── STEP 9: Portfolio Construction ────────────────")
        from portfolio.optimizer import build_portfolio

        self.portfolio_w = build_portfolio(
            alpha_scores = self.alpha_scores,
            returns      = self.returns,
            method       = method,
        )

    # ── Step 10: Risk report ───────────────────────────────────────────────────

    def step_risk_report(self) -> Dict:
        logger.info("── STEP 10: Risk Report ──────────────────────────")
        from risk.risk_model import blend_covariance, risk_report

        tickers   = self.portfolio_w.index.tolist()
        ret_sub   = self.returns[[t for t in tickers if t in self.returns.columns]].dropna(how="all")
        cov       = blend_covariance(ret_sub)

        bench_w = pd.Series(0.0, index=tickers)
        if "SPY" in tickers:
            bench_w["SPY"] = 1.0

        report = risk_report(
            self.portfolio_w, cov, ret_sub,
            benchmark_weights=bench_w if bench_w.sum() > 0 else None,
        )
        for k, v in report.items():
            if isinstance(v, float):
                logger.info(f"  {k:40s}: {v:.4f}")
            else:
                logger.info(f"  {k:40s}: {v}")

        return report

    # ── Master run ─────────────────────────────────────────────────────────────

    def run(
        self,
        portfolio_method: str = "black_litterman",
        skip_steps: Optional[list] = None,
    ) -> Tuple[pd.Series, pd.Series, Dict]:
        """
        Execute all pipeline steps in order.

        Returns
        -------
        alpha_scores  : pd.Series  (ticker → alpha score, descending)
        portfolio_w   : pd.Series  (ticker → weight)
        risk_report   : dict
        """
        skip_steps = set(skip_steps or [])
        _setup_logging(CFG.LOG_DIR)
        logger.info("=" * 55)
        logger.info("  QUANTALPHA PIPELINE  —  " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
        logger.info(f"  Universe: {len(self.tickers)} assets | Start: {self.start}")
        logger.info(f"  Macro regime: {self.macro_regime or 'TBD'}")
        logger.info("=" * 55)

        if 1 not in skip_steps: self.step_market_data()
        if 2 not in skip_steps: self.step_news_sentiment()
        if 3 not in skip_steps: self.step_social_sentiment()
        if 4 not in skip_steps: self.step_macro()
        if 5 not in skip_steps: self.step_technical()
        if 6 not in skip_steps: self.step_feature_matrix()
        if 7 not in skip_steps: self.step_model()
        if 8 not in skip_steps: self.step_alpha_scores()
        if 9 not in skip_steps: self.step_portfolio(portfolio_method)

        report = {}
        if 10 not in skip_steps:
            try:
                report = self.step_risk_report()
            except Exception as e:
                logger.warning(f"Risk report failed: {e}")

        logger.info("Pipeline complete.")
        return self.alpha_scores, self.portfolio_w, report
