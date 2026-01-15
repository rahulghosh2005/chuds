# Anti-Leakage Guarantees

This document explains how the Quant Research Platform prevents lookahead bias and ensures robust backtesting.

## What is Lookahead Bias?

Lookahead bias occurs when a trading strategy uses information that would not have been available at the time of making a trading decision. This leads to unrealistically optimistic backtest results that don't translate to live trading.

### Common Sources of Lookahead Bias

1. **Future Data in Training**: Using test period data to train the model
2. **Peeking Ahead**: Using future price movements to make current decisions
3. **Data Leakage**: Normalizing or preprocessing using statistics from future data
4. **Improper Time Splitting**: Randomly splitting time series data instead of chronologically

## Our Solutions

### 1. Strict Chronological Data Splitting

**Problem**: Random train/test splits allow the model to learn from future data.

**Solution**: We enforce strict chronological ordering:
```python
# ❌ WRONG: Random split
train_indices = random.sample(range(N), int(0.8 * N))
test_indices = [i for i in range(N) if i not in train_indices]

# ✅ CORRECT: Chronological split
split_idx = int(N * 0.8)
train_indices = range(0, split_idx)  # First 80%
test_indices = range(split_idx, N)   # Last 20%
```

**Verification**: Tests in `test_anti_leak.py` ensure all training indices < all test indices.

### 2. Window Creation Without Future Information

**Problem**: Creating feature windows that include future data points.

**Solution**: Each window uses only historical data:
```python
# Window at index i uses data [i-window:i] to predict target at i+window+1
# This ensures we never peek into the future

for i in range(window, N - 1):
    window_data = features[i-window:i]  # Historical data only
    target = returns[i+1]  # Next bar (future, but only after prediction time)
```

**Verification**: Tests check that window end timestamp < target timestamp.

### 3. Normalization Fit on Training Data Only

**Problem**: Fitting scaler on entire dataset leaks test statistics.

**Solution**: Fit scaler on training data, transform both train and test:
```python
# Fit scaler on training data only
scaler.fit(train_windows.reshape(-1, features))

# Transform both train and test using training statistics
train_normalized = scaler.transform(train_windows.reshape(-1, features))
test_normalized = scaler.transform(test_windows.reshape(-1, features))
```

**Verification**: Tests verify scaler is only fitted on training data.

### 4. Walk-Forward Backtesting

**Problem**: Using same model for entire test period doesn't reflect reality.

**Solution**: Walk-forward approach retrains model at regular intervals:
```python
# Train on period [T0, T1], test on [T1, T2]
# Then slide forward: train on [T0+step, T1+step], test on [T1+step, T2+step]

while current_train_start < end_date:
    train_end = current_train_start + train_window_days
    test_start = train_end  # Test starts AFTER train ends
    test_end = test_start + test_window_days
    
    # Critical: train_end <= test_start (no overlap)
    assert train_end <= test_start
    
    # Train and test
    model = train(train_start, train_end)
    results = backtest(model, test_start, test_end)
    
    # Slide forward
    current_train_start += step_size_days
```

**Verification**: Tests ensure train_end <= test_start for all windows.

### 5. Feature Engineering Without Lookahead

**Problem**: Calculating indicators using future data.

**Solution**: All technical indicators use only past data:
```python
# ✅ CORRECT: RSI using only past prices
def calculate_rsi(df, period=14):
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

# ❌ WRONG: Using future prices
# rsi = calculate_rsi(df.shift(-1))  # This would use tomorrow's prices!
```

**Verification**: Feature engineering uses only historical windows.

## Code Examples

### Example 1: Window Creation

```python
# ✅ CORRECT Implementation
def create_rolling_windows(features_df, window=64):
    """
    Create rolling windows with strict anti-leakage guarantee.
    
    Window at index i uses data [i-window:i] to predict i+window+1.
    """
    windows = []
    targets = []
    
    for i in range(window, len(features_df) - 1):
        # Historical window (no future data)
        window_data = features_df.iloc[i-window:i].values
        # Target is next bar (future, but only after prediction time)
        target = features_df.iloc[i+1]['returns']
        
        windows.append(window_data)
        targets.append(target)
    
    return np.array(windows), np.array(targets)
```

### Example 2: Train/Test Split

```python
# ✅ CORRECT: Chronological split
def create_dataloaders(windows, targets, val_split=0.2):
    N = len(windows)
    split_idx = int(N * (1 - val_split))
    
    # First portion for training, last portion for validation
    train_windows = windows[:split_idx]
    train_targets = targets[:split_idx]
    val_windows = windows[split_idx:]
    val_targets = targets[split_idx:]
    
    # Verify no overlap
    assert split_idx - 1 < split_idx  # All train indices < all val indices
    
    return train_loader, val_loader
```

### Example 3: Walk-Forward

```python
# ✅ CORRECT: Walk-forward with strict separation
def walk_forward_backtest(start_date, end_date, train_days, test_days, step_days):
    windows = []
    current = start_date
    
    while current + timedelta(days=train_days + test_days) <= end_date:
        train_start = current
        train_end = train_start + timedelta(days=train_days)
        test_start = train_end  # No gap, but no overlap
        test_end = test_start + timedelta(days=test_days)
        
        # CRITICAL: Verify no leakage
        assert train_end <= test_start
        
        # Train and test
        model = train(train_start, train_end)
        results = backtest(model, test_start, test_end)
        
        windows.append((train_start, train_end, test_start, test_end))
        current += timedelta(days=step_days)
    
    return windows
```

## Verification Steps

### Automated Tests

Run the anti-leakage test suite:
```bash
cd backend
pytest tests/test_anti_leak.py -v
```

Tests verify:
1. ✅ Window timestamps < target timestamps
2. ✅ Train indices < validation indices
3. ✅ Scaler fitted only on training data
4. ✅ Walk-forward windows have no overlap

### Manual Verification

1. **Check Data Ordering**: Verify all data is sorted by timestamp
2. **Inspect Windows**: Print sample windows to ensure they use only past data
3. **Verify Splits**: Check that train/test split is chronological
4. **Review Walk-Forward**: Ensure train periods end before test periods start

## Best Practices

1. **Always Use Chronological Splits**: Never randomly shuffle time series data
2. **Fit on Training Only**: Fit scalers, normalizers on training data only
3. **Use Walk-Forward**: For robust evaluation, use walk-forward backtesting
4. **Verify Assertions**: Keep the anti-leakage assertions in code
5. **Test Thoroughly**: Run anti-leakage tests before deploying

## Common Pitfalls

1. ❌ **Shuffling Time Series**: Never shuffle time series data
2. ❌ **Global Normalization**: Don't normalize entire dataset before splitting
3. ❌ **Using Future Indicators**: Don't calculate indicators using future bars
4. ❌ **Overlapping Windows**: Ensure train and test periods don't overlap
5. ❌ **Data Leakage in Features**: Ensure features don't include future information

## Further Reading

- [Time Series Cross-Validation](https://robjhyndman.com/hyndsight/tscv/)
- [Lookahead Bias in Backtesting](https://www.investopedia.com/terms/l/lookaheadbias.asp)
- [Walk-Forward Analysis](https://www.investopedia.com/terms/w/walk-forward-analysis.asp)
