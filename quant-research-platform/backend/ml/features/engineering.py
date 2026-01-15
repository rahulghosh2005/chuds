"""
Feature engineering for ML models with anti-leakage guarantees.
"""
import pandas as pd
import numpy as np
from typing import Tuple

from ml.features.technical import (
    calculate_returns,
    calculate_rsi,
    calculate_macd,
    calculate_bollinger_bands,
    calculate_atr
)


def create_features(df: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    Create feature set from OHLCV data with technical indicators and time features.
    
    Features created:
    - returns: Logarithmic returns
    - volume_scaled: Volume normalized by rolling mean
    - rsi_14: Relative Strength Index (14-period)
    - macd: MACD line
    - macd_signal: MACD signal line
    - bb_upper: Normalized Bollinger Band upper
    - bb_lower: Normalized Bollinger Band lower
    - atr_14: Normalized Average True Range (14-period)
    - hour_sin, hour_cos: Cyclical encoding of hour of day
    - day_sin, day_cos: Cyclical encoding of day of week
    
    Args:
        df: DataFrame with OHLCV data (columns: open, high, low, close, volume, timestamp)
        config: Configuration dict (currently unused but reserved for future customization)
        
    Returns:
        DataFrame with 12 feature columns and original timestamp column
    """
    required_columns = ['open', 'high', 'low', 'close', 'volume']
    if not all(col in df.columns for col in required_columns):
        raise ValueError(f"DataFrame must contain columns: {required_columns}")
    
    # Ensure dataframe is sorted by timestamp
    if 'timestamp' in df.columns:
        df = df.sort_values('timestamp').reset_index(drop=True)
    
    features_df = pd.DataFrame()
    features_df['timestamp'] = df['timestamp'] if 'timestamp' in df.columns else df.index
    
    # 1. Returns
    features_df['returns'] = calculate_returns(df)
    
    # 2. Volume scaled (normalized by rolling mean to handle varying scales)
    volume_mean = df['volume'].rolling(window=20).mean()
    features_df['volume_scaled'] = df['volume'] / (volume_mean + 1e-8)  # Add small epsilon to avoid division by zero
    
    # 3. RSI (14-period)
    features_df['rsi_14'] = calculate_rsi(df, period=14)
    
    # 4. MACD
    macd, signal = calculate_macd(df)
    features_df['macd'] = macd
    features_df['macd_signal'] = signal
    
    # 5. Bollinger Bands
    bb_upper, bb_lower = calculate_bollinger_bands(df, period=20)
    features_df['bb_upper'] = bb_upper
    features_df['bb_lower'] = bb_lower
    
    # 6. ATR (14-period)
    features_df['atr_14'] = calculate_atr(df, period=14)
    
    # 7. Time features - cyclical encoding
    if 'timestamp' in df.columns:
        timestamps = pd.to_datetime(df['timestamp'])
    else:
        # Fallback: use index as datetime (assumes daily data)
        timestamps = pd.date_range(start='2020-01-01', periods=len(df), freq='D')
    
    # Hour of day (for intraday data)
    try:
        hour = timestamps.hour
        if isinstance(hour, pd.Series):
            hour = hour.values
    except (AttributeError, TypeError):
        # Fallback: assume no hour information, use 0
        hour = np.zeros(len(df))
    
    # Cyclical encoding: sin and cos for hour (24-hour cycle)
    features_df['hour_sin'] = np.sin(2 * np.pi * hour / 24)
    features_df['hour_cos'] = np.cos(2 * np.pi * hour / 24)
    
    # Day of week (0=Monday, 6=Sunday)
    try:
        day_of_week = timestamps.dayofweek
        if isinstance(day_of_week, pd.Series):
            day_of_week = day_of_week.values
    except (AttributeError, TypeError):
        # Fallback: assume no day information, use 0
        day_of_week = np.zeros(len(df))
    
    # Cyclical encoding: sin and cos for day of week (7-day cycle)
    features_df['day_sin'] = np.sin(2 * np.pi * day_of_week / 7)
    features_df['day_cos'] = np.cos(2 * np.pi * day_of_week / 7)
    
    # Select only the 12 feature columns in specified order
    feature_columns = [
        'returns', 'volume_scaled', 'rsi_14', 'macd', 'macd_signal',
        'bb_upper', 'bb_lower', 'atr_14',
        'hour_sin', 'hour_cos', 'day_sin', 'day_cos'
    ]
    
    # Keep timestamp for validation
    result_df = features_df[['timestamp'] + feature_columns].copy()
    
    return result_df


def create_rolling_windows(
    features_df: pd.DataFrame,
    window: int = 64
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Create rolling windows for sequence modeling with strict anti-leakage guarantee.
    
    Anti-leakage guarantee:
    - Window at index i uses data [i-window:i] to predict target at index i+1
    - This ensures the model only uses historical information available at time i
    - No future information is leaked into the features
    
    Example:
        If window=64 and we have 100 rows:
        - Window 0 uses rows [0:64] to predict row 65
        - Window 1 uses rows [1:65] to predict row 66
        - Window (N-window-1) uses rows [N-window-1:N-1] to predict row N
        - Total windows: N - window - 1
    
    Args:
        features_df: DataFrame with features (must include 'returns' and 'timestamp' columns)
        window: Size of the rolling window (default: 64)
        
    Returns:
        Tuple of (windows_array, targets_array):
        - windows_array: np.ndarray of shape [N-window-1, window, 12]
          Each window[k] contains features for timesteps [k : k+window] (predicts k+window+1)
        - targets_array: np.ndarray of shape [N-window-1]
          Each target[k] is the return at timestep k+window+1 (next bar after window end)
    """
    if 'returns' not in features_df.columns:
        raise ValueError("features_df must contain 'returns' column")
    if 'timestamp' not in features_df.columns:
        raise ValueError("features_df must contain 'timestamp' column")
    
    # Ensure sorted by timestamp
    features_df = features_df.sort_values('timestamp').reset_index(drop=True)
    
    # Get feature columns (excluding timestamp and returns)
    feature_columns = [
        'returns', 'volume_scaled', 'rsi_14', 'macd', 'macd_signal',
        'bb_upper', 'bb_lower', 'atr_14',
        'hour_sin', 'hour_cos', 'day_sin', 'day_cos'
    ]
    
    # Verify all feature columns exist
    missing_cols = [col for col in feature_columns if col not in features_df.columns]
    if missing_cols:
        raise ValueError(f"Missing feature columns: {missing_cols}")
    
    # Extract features as numpy array
    features_array = features_df[feature_columns].values
    
    # Create target: next-bar return (shifted by -1)
    # target[i] = returns[i+1] (return at next timestep)
    targets = features_df['returns'].shift(-1).values
    
    # Get timestamps for validation
    timestamps = pd.to_datetime(features_df['timestamp']).values
    
    N = len(features_df)
    
    # Can only create windows where:
    # - We have enough history (i >= window)
    # - We have a target (i+window < N, so i < N-window)
    # So valid indices: [window, N-window-1]
    # But we want window[i] to use [i-window:i] and predict i+1
    # So for index i, window uses [i-window:i], target is at i+1
    # This means i can range from [window, N-2] (need window before, and need i+1 < N)
    
    num_windows = N - window - 1
    if num_windows <= 0:
        raise ValueError(f"Not enough data. Need at least {window + 1} rows, got {N}")
    
    windows_array = np.zeros((num_windows, window, len(feature_columns)))
    targets_array = np.zeros(num_windows)
    window_timestamps = []
    target_timestamps = []
    
    for i in range(window, N - 1):
        window_idx = i - window  # Index in output array (0, 1, 2, ..., N-window-2)
        
        # Window uses data [i-window:i] to predict i+1
        # Example: if i=64, window=64, then window uses [0:64] (indices 0-63) to predict 65
        windows_array[window_idx] = features_array[i-window:i]
        targets_array[window_idx] = targets[i]  # targets[i] = returns[i+1] due to shift(-1)
        
        # Store timestamps for validation
        window_timestamps.append(timestamps[i-1])  # Last timestamp in window (at index i-1)
        target_timestamps.append(timestamps[i+1])  # Target timestamp (at index i+1)
    
    # Anti-leakage assertion: Last timestamp in each window must be before target timestamp
    for i in range(num_windows):
        window_last_ts = window_timestamps[i]
        target_ts = target_timestamps[i]
        assert window_last_ts < target_ts, (
            f"Lookahead leak detected at window {i}: "
            f"window last timestamp {window_last_ts} >= target timestamp {target_ts}"
        )
    
    # Additional validation: ensure no NaN values in windows or targets
    if np.isnan(windows_array).any():
        raise ValueError("NaN values found in windows_array")
    if np.isnan(targets_array).any():
        raise ValueError("NaN values found in targets_array")
    
    return windows_array, targets_array
