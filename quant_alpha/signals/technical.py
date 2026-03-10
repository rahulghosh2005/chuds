"""
signals/technical.py — Technical factor library.

Computes a comprehensive set of price/volume-based alpha signals,
all normalised cross-sectionally (universe-neutral z-scores or rank scores).

Factor families:
  - Momentum       : time-series momentum at multiple horizons
  - Mean Reversion : short-term reversal, Bollinger squeeze
  - Trend          : moving average crossovers, ADX
  - Volume         : OBV, VWAP deviation, volume surge
  - Volatility     : realised vol, ATR, vol-of-vol (Garman-Klass)
  - Quality        : price efficiency, stability metrics
"""

from __future__ import annotations

import logging
from typing import Dict, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ── Utility ────────────────────────────────────────────────────────────────────

def _cs_zscore(df: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional z-score each row (date)."""
    mu  = df.mean(axis=1)
    std = df.std(axis=1).replace(0, np.nan)
    return df.sub(mu, axis=0).div(std, axis=0)


def _winsorise(df: pd.DataFrame, z: float = 3.0) -> pd.DataFrame:
    """Winsorise at ±z standard deviations cross-sectionally."""
    return df.clip(-z, z)


def _safe_divide(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    return a.div(b.replace(0, np.nan))


# ── Momentum factors ───────────────────────────────────────────────────────────

def momentum(
    returns: pd.DataFrame,
    windows: tuple[int, ...] = (21, 63, 126, 252),
) -> Dict[str, pd.DataFrame]:
    """
    Time-series momentum at multiple lookback windows.
    Classic Jegadeesh-Titman: cumulative return over [t-window, t-1].
    The skip of 1 day avoids short-term reversal contamination.
    """
    factors = {}
    for w in windows:
        # Shift by 1 to skip the most recent day (avoid microstructure noise)
        cum_ret = returns.shift(1).rolling(w).sum()
        factors[f"mom_{w}d"] = _cs_zscore(_winsorise(cum_ret))
    return factors


def momentum_12_1(returns: pd.DataFrame) -> pd.DataFrame:
    """
    Classic 12-1 month momentum: 12-month cumulative return excluding last month.
    """
    cum_12m = returns.shift(21).rolling(252).sum()
    return _cs_zscore(_winsorise(cum_12m))


def idiosyncratic_momentum(
    returns: pd.DataFrame,
    market_returns: Optional[pd.Series] = None,
    window: int = 126,
) -> pd.DataFrame:
    """
    Residual momentum: cumulative residual return after removing market beta.
    """
    if market_returns is None:
        return _cs_zscore(_winsorise(returns.rolling(window).sum()))

    betas   = returns.rolling(window).apply(
        lambda x: np.polyfit(market_returns.loc[x.index].fillna(0), x.fillna(0), 1)[0]
        if len(x) > 10 else np.nan, raw=False
    )
    mkt_ret_wide = pd.DataFrame(
        {col: market_returns for col in returns.columns},
        index=returns.index
    )
    residuals = returns - betas * mkt_ret_wide
    return _cs_zscore(_winsorise(residuals.rolling(window).sum()))


# ── Mean reversion factors ─────────────────────────────────────────────────────

def short_term_reversal(returns: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """
    Short-term reversal: negative of recent return (week-level).
    Captures over-reaction / bid-ask bounce.
    """
    rev = -returns.rolling(window).sum()
    return _cs_zscore(_winsorise(rev))


def bollinger_band_z(
    close: pd.DataFrame,
    window: int = 20,
    n_std: float = 2.0,
) -> pd.DataFrame:
    """
    Bollinger Band %B: position of price within the band.
      0 = at lower band (oversold),  1 = at upper band (overbought)
    Mapped to [-1, +1] where +1 = price at upper band (mean-revert short signal).
    """
    ma       = close.rolling(window).mean()
    std      = close.rolling(window).std()
    upper    = ma + n_std * std
    lower    = ma - n_std * std
    band_pct = _safe_divide(close - lower, upper - lower)
    # Negate for use as reversion signal (high %B → expect reversion down)
    rev_signal = -(band_pct * 2 - 1)
    return _cs_zscore(_winsorise(rev_signal))


def rsi_reversal(close: pd.DataFrame, window: int = 14) -> pd.DataFrame:
    """
    RSI-based mean-reversion signal.
    Converts RSI to a z-scored, cross-sectional signal.
    RSI < 30 → oversold (+1), RSI > 70 → overbought (-1).
    """
    delta = close.diff()
    gain  = delta.where(delta > 0, 0.0).rolling(window).mean()
    loss  = (-delta.where(delta < 0, 0.0)).rolling(window).mean()
    rs    = _safe_divide(gain, loss)
    rsi   = 100 - 100 / (1 + rs)
    # Invert so low RSI (oversold) → positive signal
    signal = (50 - rsi) / 50.0
    return _cs_zscore(_winsorise(signal))


# ── Trend factors ──────────────────────────────────────────────────────────────

def ma_crossover(
    close: pd.DataFrame,
    fast: int = 20,
    slow: int = 50,
) -> pd.DataFrame:
    """
    Moving average crossover signal: (fast MA - slow MA) / slow MA.
    Positive = price trending up; negative = trending down.
    """
    fast_ma = close.rolling(fast).mean()
    slow_ma = close.rolling(slow).mean()
    signal  = _safe_divide(fast_ma - slow_ma, slow_ma)
    return _cs_zscore(_winsorise(signal))


def macd_signal(
    close: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal_window: int = 9,
) -> pd.DataFrame:
    """
    MACD histogram (MACD line minus signal line).
    Normalised by price to make cross-sectionally comparable.
    """
    ema_fast   = close.ewm(span=fast,   adjust=False).mean()
    ema_slow   = close.ewm(span=slow,   adjust=False).mean()
    macd_line  = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal_window, adjust=False).mean()
    histogram  = _safe_divide(macd_line - signal_line, close)
    return _cs_zscore(_winsorise(histogram))


def price_above_ma(close: pd.DataFrame, window: int = 200) -> pd.DataFrame:
    """
    Binary trend indicator: +1 if price > N-day MA, -1 otherwise.
    Cross-sectionally scored.
    """
    ma     = close.rolling(window).mean()
    signal = (close > ma).astype(float) * 2 - 1
    return _cs_zscore(signal)


def trend_strength_adx(
    high: pd.DataFrame,
    low: pd.DataFrame,
    close: pd.DataFrame,
    window: int = 14,
) -> pd.DataFrame:
    """
    ADX-inspired trend strength (direction-aware ADX).
    Combines ADX magnitude with +DI/-DI direction.
    """
    # True Range
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low  - close.shift(1)).abs()
    tr  = pd.concat([tr1, tr2, tr3]).groupby(level=0).max()

    # Directional movement
    up_move   = high - high.shift(1)
    down_move = low.shift(1) - low
    pos_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    neg_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

    smooth_tr   = tr.ewm(alpha=1/window,  adjust=False).mean()
    smooth_pdm  = pos_dm.ewm(alpha=1/window, adjust=False).mean()
    smooth_ndm  = neg_dm.ewm(alpha=1/window, adjust=False).mean()

    pdi = 100 * _safe_divide(smooth_pdm, smooth_tr)
    ndi = 100 * _safe_divide(smooth_ndm, smooth_tr)

    # Direction-aware signal: +ADX if bullish trend, -ADX if bearish
    dx      = 100 * _safe_divide((pdi - ndi).abs(), pdi + ndi)
    adx     = dx.ewm(span=window, adjust=False).mean()
    direction = np.sign(pdi - ndi)
    signal  = adx * direction / 100.0

    return _cs_zscore(_winsorise(signal))


# ── Volume factors ─────────────────────────────────────────────────────────────

def volume_surge(
    volume: pd.DataFrame,
    window: int = 20,
) -> pd.DataFrame:
    """
    Abnormal volume: today's volume / rolling mean volume (z-scored).
    High relative volume often precedes price moves.
    """
    avg_vol   = volume.rolling(window).mean()
    surge     = _safe_divide(volume, avg_vol)
    return _cs_zscore(_winsorise(surge))


def obv_momentum(
    close: pd.DataFrame,
    volume: pd.DataFrame,
    window: int = 21,
) -> pd.DataFrame:
    """
    On-Balance Volume momentum: rate of change of OBV over `window` days.
    """
    direction = np.sign(close.diff())
    obv       = (volume * direction).cumsum()
    obv_roc   = obv.diff(window)
    return _cs_zscore(_winsorise(obv_roc))


def vwap_deviation(
    close: pd.DataFrame,
    volume: pd.DataFrame,
    window: int = 20,
) -> pd.DataFrame:
    """
    Price deviation from VWAP (rolling).  Negative = price below VWAP → buy bias.
    """
    dollar_vol = close * volume
    vwap       = dollar_vol.rolling(window).sum() / volume.rolling(window).sum()
    deviation  = _safe_divide(close - vwap, vwap)
    # Negate: trading towards VWAP is the mean-reversion signal
    return _cs_zscore(_winsorise(-deviation))


# ── Volatility factors ─────────────────────────────────────────────────────────

def realised_vol_z(
    returns: pd.DataFrame,
    short_window: int = 5,
    long_window: int = 63,
) -> pd.DataFrame:
    """
    Vol-of-vol: z-score of short-term realised vol relative to longer-term baseline.
    High = volatility spike (usually mean-reverting / risk-off signal).
    """
    short_vol = returns.rolling(short_window).std() * np.sqrt(252)
    long_vol  = returns.rolling(long_window).std()  * np.sqrt(252)
    signal    = _safe_divide(short_vol - long_vol, long_vol)
    return _cs_zscore(_winsorise(signal))


def garman_klass_vol(
    open_: pd.DataFrame,
    high: pd.DataFrame,
    low: pd.DataFrame,
    close: pd.DataFrame,
    window: int = 21,
) -> pd.DataFrame:
    """
    Garman-Klass volatility estimator (more efficient than close-to-close).
    GK = sqrt(0.5*(log(H/L))^2 - (2*log2-1)*(log(C/O))^2)
    Returns annualised vol z-score.
    """
    hl  = (np.log(high / low.replace(0, np.nan))) ** 2
    co  = (np.log(close / open_.replace(0, np.nan))) ** 2
    gk  = (0.5 * hl - (2 * np.log(2) - 1) * co) ** 0.5 * np.sqrt(252)
    gk_smooth = gk.rolling(window).mean()
    return _cs_zscore(_winsorise(gk_smooth))


def atr_factor(
    high: pd.DataFrame,
    low: pd.DataFrame,
    close: pd.DataFrame,
    window: int = 14,
) -> pd.DataFrame:
    """
    ATR normalised by price — a risk-adjusted volatility measure.
    """
    tr  = pd.concat([
        (high - low),
        (high - close.shift(1)).abs(),
        (low  - close.shift(1)).abs(),
    ]).groupby(level=0).max()
    atr = tr.ewm(span=window, adjust=False).mean()
    n_atr = _safe_divide(atr, close)  # normalise
    # Low ATR = low risk = quality-like (positive signal)
    return _cs_zscore(_winsorise(-n_atr))


# ── Master factor builder ──────────────────────────────────────────────────────

def compute_all_technical_factors(
    close: pd.DataFrame,
    returns: pd.DataFrame,
    high: Optional[pd.DataFrame] = None,
    low: Optional[pd.DataFrame] = None,
    open_: Optional[pd.DataFrame] = None,
    volume: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Compute all technical factors for every ticker × date.
    Returns a (date, ticker × factor) MultiIndex DataFrame.

    Each row is one (date, ticker) observation; columns are factor values.
    This is the format expected by the composite signal / ML model.
    """
    logger.info("Computing technical factors …")
    factor_dfs: Dict[str, pd.DataFrame] = {}

    # ── Momentum ──────────────────────────────────────────────────────────────
    for name, df in momentum(returns).items():
        factor_dfs[name] = df
    factor_dfs["mom_12_1"] = momentum_12_1(returns)

    # ── Mean reversion ────────────────────────────────────────────────────────
    factor_dfs["short_rev"]        = short_term_reversal(returns)
    factor_dfs["bollinger_rev"]    = bollinger_band_z(close)
    factor_dfs["rsi_rev"]          = rsi_reversal(close)

    # ── Trend ─────────────────────────────────────────────────────────────────
    factor_dfs["ma_cross_20_50"]   = ma_crossover(close, 20, 50)
    factor_dfs["ma_cross_50_200"]  = ma_crossover(close, 50, 200)
    factor_dfs["macd"]             = macd_signal(close)
    factor_dfs["price_above_200"]  = price_above_ma(close)

    # ── Volume (optional, only if volume data available) ─────────────────────
    if volume is not None and not volume.empty:
        factor_dfs["vol_surge"]    = volume_surge(volume)
        factor_dfs["obv_mom"]      = obv_momentum(close, volume)
        factor_dfs["vwap_dev"]     = vwap_deviation(close, volume)

    # ── Volatility (OHLC needed for full set) ────────────────────────────────
    factor_dfs["real_vol_z"]       = realised_vol_z(returns)
    if high is not None and low is not None:
        factor_dfs["atr_factor"]   = atr_factor(high, low, close)
        if open_ is not None:
            factor_dfs["gk_vol"]   = garman_klass_vol(open_, high, low, close)
        if volume is not None:
            factor_dfs["adx"]      = trend_strength_adx(high, low, close)

    # ── Stack into MultiIndex: (date, ticker) ────────────────────────────────
    stacked_frames = []
    for factor_name, factor_df in factor_dfs.items():
        s = factor_df.stack(dropna=False)
        s.name = factor_name
        stacked_frames.append(s)

    panel = pd.concat(stacked_frames, axis=1)
    panel.index.names = ["date", "ticker"]
    logger.info(
        f"Technical factors built: {panel.shape[1]} factors, "
        f"{panel.index.get_level_values('date').nunique()} dates, "
        f"{panel.index.get_level_values('ticker').nunique()} tickers"
    )
    return panel
