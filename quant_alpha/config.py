"""
config.py — Central configuration for QuantAlpha.

All API keys, universe definitions, model hyper-parameters, and risk limits
live here. Override any field with environment variables or by instantiating
your own Config object.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List


@dataclass
class Config:
    # ── API Keys ──────────────────────────────────────────────────────────────
    # Set via environment variables for production security.
    NEWS_API_KEY: str          = os.getenv("NEWS_API_KEY",          "YOUR_NEWSAPI_KEY")
    FRED_API_KEY: str          = os.getenv("FRED_API_KEY",          "YOUR_FRED_API_KEY")
    REDDIT_CLIENT_ID: str      = os.getenv("REDDIT_CLIENT_ID",      "YOUR_REDDIT_CLIENT_ID")
    REDDIT_CLIENT_SECRET: str  = os.getenv("REDDIT_CLIENT_SECRET",  "YOUR_REDDIT_SECRET")
    REDDIT_USER_AGENT: str     = os.getenv("REDDIT_USER_AGENT",     "quant_alpha/1.0")

    # ── Asset Universe ────────────────────────────────────────────────────────
    EQUITY_TICKERS: List[str] = field(default_factory=lambda: [
        "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B",
        "JPM", "JNJ", "V",  "PG",  "MA",  "HD",  "CVX", "MRK", "ABBV",
        "PEP",  "KO",  "AVGO", "COST", "WMT", "BAC", "TMO", "MCD", "ACN",
        "CSCO", "NEE", "ABT",  "NFLX", "LIN", "DHR", "TXN", "PM",  "UPS",
        "ORCL", "ADBE", "QCOM", "UNH",  "LOW",
    ])
    ETF_TICKERS: List[str] = field(default_factory=lambda: [
        "SPY", "QQQ", "IWM", "GLD", "TLT", "USO", "HYG", "EFA",
    ])
    CRYPTO_TICKERS: List[str] = field(default_factory=lambda: [
        "BTC-USD", "ETH-USD",
    ])
    FX_TICKERS: List[str] = field(default_factory=lambda: [
        "EURUSD=X", "GBPUSD=X", "JPYUSD=X",
    ])

    @property
    def ALL_TICKERS(self) -> List[str]:
        return (
            self.EQUITY_TICKERS
            + self.ETF_TICKERS
            + self.CRYPTO_TICKERS
            + self.FX_TICKERS
        )

    # ── Data / Cache Settings ─────────────────────────────────────────────────
    LOOKBACK_YEARS: int        = 3      # Historical window for model training
    SIGNAL_LOOKBACK_DAYS: int  = 252    # Rolling window for factor computation (1 yr)
    RETRAIN_FREQUENCY: int     = 21     # Re-train model every ~1 calendar month
    DATA_DIR: str              = "data_cache"
    LOG_DIR: str               = "logs"

    # ── Model Hyper-parameters ────────────────────────────────────────────────
    MODEL_TYPE: str            = "xgboost"   # xgboost | lightgbm | ridge
    N_ESTIMATORS: int          = 300
    MAX_DEPTH: int             = 4
    LEARNING_RATE: float       = 0.05
    SUBSAMPLE: float           = 0.8
    COLSAMPLE_BYTREE: float    = 0.8
    CROSS_VAL_FOLDS: int       = 5
    TARGET_HORIZON: int        = 5           # Predict 5-day forward return

    # ── Signal blend weights (fallback if ML unavailable) ─────────────────────
    TECHNICAL_WEIGHT: float    = 0.35
    SENTIMENT_WEIGHT: float    = 0.30
    MACRO_WEIGHT: float        = 0.20
    SOCIAL_WEIGHT: float       = 0.15

    # ── Risk & Portfolio ──────────────────────────────────────────────────────
    MAX_POSITION_PCT: float            = 0.10   # 10% max single name
    MAX_SECTOR_PCT: float              = 0.30   # 30% max single sector
    VOL_TARGET_ANNUALISED: float       = 0.15   # 15% annualised portfolio vol
    TRANSACTION_COST_BPS: float        = 5.0    # 5 bps per-side
    MARKET_IMPACT_FACTOR: float        = 0.1    # sqrt-linear impact coefficient
    KELLY_FRACTION: float              = 0.5    # Half-Kelly position sizing
    COV_HALFLIFE_DAYS: int             = 63     # EWMA half-life (~1 quarter)
    MIN_HISTORY_DAYS: int              = 63     # Skip ticker if < this many rows

    # ── Backtest ──────────────────────────────────────────────────────────────
    BACKTEST_START: str        = "2022-01-01"
    BACKTEST_END: str          = "2025-01-01"
    REBALANCE_FREQ: str        = "W"     # W = weekly  |  M = monthly  |  D = daily

    # ── Sentiment / NLP ───────────────────────────────────────────────────────
    SENTIMENT_MODEL: str       = "finbert"   # finbert | vader | ensemble
    NEWS_LOOKBACK_DAYS: int    = 3
    REDDIT_SUBREDDITS: List[str] = field(default_factory=lambda: [
        "wallstreetbets", "investing", "stocks", "options",
    ])
    REDDIT_LOOKBACK_HOURS: int = 48
    MAX_NEWS_ARTICLES: int     = 100         # Per ticker per fetch
    MIN_SENTIMENT_ARTICLES: int = 3          # Need at least N articles to score

    # ── Macro ─────────────────────────────────────────────────────────────────
    FRED_SERIES: dict = field(default_factory=lambda: {
        "DGS10":    "10Y_Treasury",
        "DGS2":     "2Y_Treasury",
        "T10Y2Y":   "Yield_Curve_10Y2Y",
        "VIXCLS":   "VIX",
        "DEXUSEU":  "EUR_USD",
        "CPIAUCSL": "CPI_YoY",
        "UNRATE":   "Unemployment",
        "FEDFUNDS": "Fed_Funds_Rate",
        "BAMLH0A0HYM2": "HY_Spread",
        "TEDRATE":  "TED_Spread",
    })


# Singleton — import and use directly:  from config import CFG
CFG = Config()
