"""
signals/composite.py — Alpha model: blends technical + sentiment + macro signals.

Training procedure:
  1. Build a feature matrix: technical factors + sentiment scores + macro signals.
  2. Target: cross-sectionally ranked 5-day forward return (IC-maximising).
  3. Model: XGBoost ranker (rank:pairwise) or LightGBM; fallback = ridge regression.
  4. Walk-forward validation: fit on expanding window, predict out-of-sample.
  5. Feature importance pruning: drop features with near-zero importance.

Daily inference:
  1. Load latest features for each ticker.
  2. Score with trained model.
  3. Cross-sectionally z-score the raw predictions.
  4. Apply regime tilts from macro module.
  5. Return a final alpha score per ticker.
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import CFG

logger = logging.getLogger(__name__)

MODEL_CACHE_PATH = Path(CFG.DATA_DIR) / "model" / "alpha_model.pkl"


# ── Feature assembly ───────────────────────────────────────────────────────────

def build_feature_matrix(
    technical_panel: pd.DataFrame,           # MultiIndex (date, ticker) × factor_cols
    news_scores: Optional[pd.DataFrame],     # date-indexed, ticker columns
    social_df: Optional[pd.DataFrame],       # ticker-indexed, signal columns
    macro_signals: Optional[pd.DataFrame],   # date-indexed, macro factor cols
    macro_regime: Optional[str],
    forward_returns: Optional[pd.DataFrame], # date × ticker (targets, can be None)
) -> Tuple[pd.DataFrame, Optional[pd.Series]]:
    """
    Assemble the full feature matrix X and target vector y.

    Returns
    -------
    X : DataFrame with (date, ticker) MultiIndex, feature columns
    y : Series with (date, ticker) MultiIndex of cross-sectionally ranked fwd returns
        (None if forward_returns not provided)
    """
    X = technical_panel.copy()

    # ── Merge news sentiment (broadcast latest available score per date) ───────
    if news_scores is not None and not news_scores.empty:
        # news_scores: Series indexed by ticker
        if isinstance(news_scores, pd.Series):
            news_df = pd.DataFrame(
                {"news_sentiment": news_scores.reindex(
                    X.index.get_level_values("ticker")
                ).values},
                index=X.index,
            )
        else:
            # DataFrame: date × ticker
            news_long = news_scores.stack()
            news_long.name = "news_sentiment"
            news_long.index.names = ["date", "ticker"]
            news_df = news_long.to_frame()
            X = X.join(news_df, how="left")
            news_df = None  # already merged

        if news_df is not None:
            X = X.join(news_df)

    # ── Merge social signals ──────────────────────────────────────────────────
    if social_df is not None and not social_df.empty:
        social_df = social_df.copy()
        social_df.index.name = "ticker"
        for col in social_df.columns:
            mapping = social_df[col].to_dict()
            tickers = X.index.get_level_values("ticker")
            X[col] = [mapping.get(t, 0.0) for t in tickers]

    # ── Merge macro signals (broadcast to all tickers per date) ───────────────
    if macro_signals is not None and not macro_signals.empty:
        dates = X.index.get_level_values("date")
        for col in macro_signals.columns:
            X[f"macro_{col}"] = macro_signals[col].reindex(dates).values

    # ── Regime dummy encoding ─────────────────────────────────────────────────
    if macro_regime:
        regimes = ["RISK_ON", "RISK_OFF", "STAGFLATION", "GOLDILOCKS"]
        for r in regimes:
            X[f"regime_{r}"] = float(macro_regime == r)

    # ── Target: cross-sectional rank of forward return ────────────────────────
    y = None
    if forward_returns is not None:
        fwd_long = forward_returns.stack()
        fwd_long.index.names = ["date", "ticker"]
        # Cross-sectional rank within each date: [0, 1]
        y = fwd_long.groupby(level="date").rank(pct=True)
        # Re-index to match X
        y = y.reindex(X.index)

    # Drop rows with all-NaN features
    X = X.dropna(how="all")
    if y is not None:
        y = y.reindex(X.index)

    return X, y


# ── Model training ─────────────────────────────────────────────────────────────

def _build_xgboost_model():
    try:
        import xgboost as xgb  # type: ignore
        model = xgb.XGBRegressor(
            n_estimators=CFG.N_ESTIMATORS,
            max_depth=CFG.MAX_DEPTH,
            learning_rate=CFG.LEARNING_RATE,
            subsample=CFG.SUBSAMPLE,
            colsample_bytree=CFG.COLSAMPLE_BYTREE,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=42,
            n_jobs=-1,
        )
        return model
    except ImportError:
        logger.warning("XGBoost not installed. Falling back to Ridge.")
        return None


def _build_lightgbm_model():
    try:
        import lightgbm as lgb  # type: ignore
        model = lgb.LGBMRegressor(
            n_estimators=CFG.N_ESTIMATORS,
            max_depth=CFG.MAX_DEPTH,
            learning_rate=CFG.LEARNING_RATE,
            subsample=CFG.SUBSAMPLE,
            colsample_bytree=CFG.COLSAMPLE_BYTREE,
            random_state=42,
            n_jobs=-1,
            verbose=-1,
        )
        return model
    except ImportError:
        logger.warning("LightGBM not installed. Falling back to Ridge.")
        return None


def _build_ridge_model():
    return Pipeline([
        ("scaler", StandardScaler()),
        ("ridge",  Ridge(alpha=10.0)),
    ])


def _build_model():
    if CFG.MODEL_TYPE == "xgboost":
        m = _build_xgboost_model()
        if m: return m
    if CFG.MODEL_TYPE == "lightgbm":
        m = _build_lightgbm_model()
        if m: return m
    return _build_ridge_model()


def _impute(X: pd.DataFrame) -> pd.DataFrame:
    """Fill NaN with column median (robust to outliers)."""
    return X.fillna(X.median())


def _information_coefficient(y_pred: np.ndarray, y_true: np.ndarray) -> float:
    """Spearman rank correlation (IC) between predictions and realisations."""
    if len(y_pred) < 5:
        return float("nan")
    rho, _ = spearmanr(y_pred, y_true)
    return float(rho) if not np.isnan(rho) else 0.0


def train_alpha_model(
    X: pd.DataFrame,
    y: pd.Series,
    n_splits: int = None,
) -> Tuple[object, Dict]:
    """
    Walk-forward cross-validation training.

    Splits chronologically: train on first K years, validate on next quarter,
    then expand window and repeat.  Returns the final model fitted on all data
    plus a metrics dict.
    """
    n_splits = n_splits or CFG.CROSS_VAL_FOLDS
    model    = _build_model()

    dates    = X.index.get_level_values("date").unique().sort_values()
    n_dates  = len(dates)
    fold_size = max(n_dates // (n_splits + 1), 21)

    ic_scores:   List[float] = []
    ric_scores:  List[float] = []  # IC rank (more robust)

    for fold in range(n_splits):
        train_end  = dates[min((fold + 1) * fold_size, n_dates - fold_size - 1)]
        val_start  = train_end
        val_end    = dates[min((fold + 2) * fold_size, n_dates - 1)]

        train_mask = X.index.get_level_values("date") <= train_end
        val_mask   = (X.index.get_level_values("date") > val_start) & \
                     (X.index.get_level_values("date") <= val_end)

        X_train = _impute(X[train_mask])
        y_train = y[train_mask].dropna()
        X_train = X_train.loc[y_train.index]

        X_val   = _impute(X[val_mask])
        y_val   = y[val_mask].dropna()
        X_val   = X_val.loc[y_val.index]

        if len(X_train) < 100 or len(X_val) < 10:
            continue

        fold_model = _build_model()
        fold_model.fit(X_train, y_train)

        preds = fold_model.predict(X_val)
        ic  = _information_coefficient(preds, y_val.values)
        ic_scores.append(ic)
        logger.info(f"  Fold {fold+1}/{n_splits}  IC={ic:+.4f}  n_val={len(y_val)}")

    # Final fit on all data
    X_full = _impute(X)
    y_full = y.dropna()
    X_full = X_full.loc[y_full.index]
    model.fit(X_full, y_full)

    metrics = {
        "mean_ic":    float(np.mean(ic_scores))   if ic_scores else float("nan"),
        "std_ic":     float(np.std(ic_scores))    if ic_scores else float("nan"),
        "icir":       float(np.mean(ic_scores) / (np.std(ic_scores) + 1e-8)) if ic_scores else float("nan"),
        "n_features": X_full.shape[1],
        "n_samples":  X_full.shape[0],
        "model_type": type(model).__name__,
    }
    logger.info(
        f"Training complete │ Mean IC={metrics['mean_ic']:+.4f} "
        f"│ ICIR={metrics['icir']:.2f} │ {metrics['n_features']} features"
    )

    # Persist model
    MODEL_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_CACHE_PATH, "wb") as f:
        pickle.dump({"model": model, "feature_cols": list(X_full.columns)}, f)
    logger.info(f"Model saved → {MODEL_CACHE_PATH}")

    return model, metrics


def load_model() -> Optional[Tuple[object, List[str]]]:
    """Load persisted model from disk.  Returns (model, feature_cols) or None."""
    if MODEL_CACHE_PATH.exists():
        try:
            with open(MODEL_CACHE_PATH, "rb") as f:
                payload = pickle.load(f)
            logger.info(f"Model loaded from {MODEL_CACHE_PATH}")
            return payload["model"], payload["feature_cols"]
        except Exception as e:
            logger.warning(f"Failed to load model: {e}")
    return None


# ── Daily inference ────────────────────────────────────────────────────────────

def predict_alpha_scores(
    X_today: pd.DataFrame,              # feature row per ticker (index = tickers)
    model: object,
    feature_cols: List[str],
    macro_regime: Optional[str] = None,
    regime_tilts: Optional[Dict] = None,
) -> pd.Series:
    """
    Score the universe for today.

    Returns a cross-sectionally z-scored alpha score Series indexed by ticker.
    Higher = stronger buy; lower = stronger sell.
    """
    # Align features to training columns
    X = X_today.reindex(columns=feature_cols).pipe(_impute)

    raw_scores = pd.Series(
        model.predict(X.values),
        index=X_today.index,
        name="alpha_raw",
    )

    # Cross-sectional z-score
    mu  = raw_scores.mean()
    std = raw_scores.std()
    if std > 0:
        alpha_z = (raw_scores - mu) / std
    else:
        alpha_z = raw_scores.copy()

    # Apply regime tilts if provided (scale momentum / reversal / etc. exposures)
    if regime_tilts:
        # Tilt is applied multiplicatively to the raw prediction components —
        # here we apply a simplified overall tilt to the final score.
        risk_on_tilt = regime_tilts.get("momentum", 1.0)
        alpha_z = alpha_z * risk_on_tilt

    alpha_z.name = "alpha_score"
    return alpha_z.sort_values(ascending=False)


# ── Weighted signal blend (no-ML fallback) ────────────────────────────────────

def weighted_signal_blend(
    technical_scores: pd.Series,
    news_scores: pd.Series,
    macro_score: float,
    social_scores: pd.Series,
) -> pd.Series:
    """
    Simple weighted average blend of the four signal pillars.
    Used as a fallback when the ML model has not been trained yet.
    """
    def _normalise(s: pd.Series) -> pd.Series:
        std = s.std()
        if std > 0:
            return (s - s.mean()) / std
        return s

    tech    = _normalise(technical_scores)   * CFG.TECHNICAL_WEIGHT
    news    = _normalise(news_scores)        * CFG.SENTIMENT_WEIGHT
    social  = _normalise(social_scores)      * CFG.SOCIAL_WEIGHT
    # Macro is scalar — applies as uniform tilt
    macro_tilt = macro_score * CFG.MACRO_WEIGHT

    composite = tech.add(news, fill_value=0).add(social, fill_value=0) + macro_tilt
    return composite.sort_values(ascending=False)
