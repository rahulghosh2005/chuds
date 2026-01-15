"""
Technical indicators for feature engineering.
"""
import pandas as pd
import numpy as np
from typing import Tuple


def calculate_returns(df: pd.DataFrame) -> pd.Series:
    """
    Calculate logarithmic returns from close prices.
    
    Formula: log(close / close.shift(1))
    
    Args:
        df: DataFrame with 'close' column
        
    Returns:
        Series of logarithmic returns
    """
    if 'close' not in df.columns:
        raise ValueError("DataFrame must contain 'close' column")
    
    returns = np.log(df['close'] / df['close'].shift(1))
    return returns


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    Calculate Relative Strength Index (RSI).
    
    RSI = 100 - (100 / (1 + RS))
    where RS = average gain / average loss
    
    Args:
        df: DataFrame with 'close' column
        period: Period for RSI calculation (default: 14)
        
    Returns:
        Series of RSI values (0-100)
    """
    if 'close' not in df.columns:
        raise ValueError("DataFrame must contain 'close' column")
    
    # Calculate price change
    delta = df['close'].diff()
    
    # Separate gains and losses
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    
    # Calculate average gain and loss using exponential moving average
    avg_gain = gain.ewm(span=period, adjust=False).mean()
    avg_loss = loss.ewm(span=period, adjust=False).mean()
    
    # Calculate RS and RSI
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_macd(
    df: pd.DataFrame,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> Tuple[pd.Series, pd.Series]:
    """
    Calculate MACD (Moving Average Convergence Divergence).
    
    MACD Line = 12-period EMA - 26-period EMA
    Signal Line = 9-period EMA of MACD Line
    
    Args:
        df: DataFrame with 'close' column
        fast_period: Fast EMA period (default: 12)
        slow_period: Slow EMA period (default: 26)
        signal_period: Signal line EMA period (default: 9)
        
    Returns:
        Tuple of (macd_line, signal_line) Series
    """
    if 'close' not in df.columns:
        raise ValueError("DataFrame must contain 'close' column")
    
    # Calculate EMAs
    ema_fast = df['close'].ewm(span=fast_period, adjust=False).mean()
    ema_slow = df['close'].ewm(span=slow_period, adjust=False).mean()
    
    # Calculate MACD line
    macd_line = ema_fast - ema_slow
    
    # Calculate signal line (EMA of MACD)
    signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()
    
    return macd_line, signal_line


def calculate_bollinger_bands(
    df: pd.DataFrame,
    period: int = 20,
    num_std: float = 2.0
) -> Tuple[pd.Series, pd.Series]:
    """
    Calculate normalized Bollinger Bands.
    
    Middle Band = SMA(period)
    Upper Band = Middle + (num_std * std)
    Lower Band = Middle - (num_std * std)
    Normalized = (close - middle) / (upper - lower)
    
    Args:
        df: DataFrame with 'close' column
        period: Period for moving average (default: 20)
        num_std: Number of standard deviations (default: 2.0)
        
    Returns:
        Tuple of (normalized_upper, normalized_lower) Series
    """
    if 'close' not in df.columns:
        raise ValueError("DataFrame must contain 'close' column")
    
    # Calculate middle band (SMA)
    middle_band = df['close'].rolling(window=period).mean()
    
    # Calculate standard deviation
    std = df['close'].rolling(window=period).std()
    
    # Calculate upper and lower bands
    upper_band = middle_band + (num_std * std)
    lower_band = middle_band - (num_std * std)
    
    # Normalize: (close - middle) / (upper - lower)
    # To avoid division by zero, we can use the band width
    band_width = upper_band - lower_band
    normalized_upper = (upper_band - middle_band) / band_width
    normalized_lower = (lower_band - middle_band) / band_width
    
    return normalized_upper, normalized_lower


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    Calculate Average True Range (ATR) normalized by close price.
    
    True Range = max(
        high - low,
        abs(high - close_prev),
        abs(low - close_prev)
    )
    ATR = rolling mean of True Range
    Normalized ATR = ATR / close
    
    Args:
        df: DataFrame with 'high', 'low', 'close' columns
        period: Period for ATR calculation (default: 14)
        
    Returns:
        Series of normalized ATR values
    """
    required_columns = ['high', 'low', 'close']
    if not all(col in df.columns for col in required_columns):
        raise ValueError(f"DataFrame must contain {required_columns} columns")
    
    # Calculate True Range components
    tr1 = df['high'] - df['low']
    tr2 = abs(df['high'] - df['close'].shift(1))
    tr3 = abs(df['low'] - df['close'].shift(1))
    
    # True Range is the maximum of the three
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    # Calculate ATR using rolling mean
    atr = true_range.rolling(window=period).mean()
    
    # Normalize by close price
    normalized_atr = atr / df['close']
    
    return normalized_atr
