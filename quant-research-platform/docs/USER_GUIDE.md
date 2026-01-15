# User Guide

This guide will help you get started with the Quant Research Platform.

## Table of Contents

1. [Getting Started](#getting-started)
2. [Creating a Strategy](#creating-a-strategy)
3. [Training a Model](#training-a-model)
4. [Running a Backtest](#running-a-backtest)
5. [Paper Trading](#paper-trading)

## Getting Started

### Registration and Login

1. Navigate to the registration page
2. Create an account with your email and password
3. Log in with your credentials

### Dashboard Overview

After logging in, you'll see the dashboard with:
- **Statistics**: Number of strategies, models, and backtests
- **Recent Activity**: Latest actions and updates
- **Quick Actions**: Create strategy, train model, run backtest

## Creating a Strategy

A strategy defines how your trading system will operate.

### Step 1: Basic Information

1. Click "New Strategy" from the dashboard
2. Enter strategy name and description
3. Select trading symbols (e.g., AAPL, MSFT)
4. Choose timeframe (1d, 1h, etc.)

### Step 2: Feature Configuration

Select technical indicators to use:
- RSI (Relative Strength Index)
- MACD (Moving Average Convergence Divergence)
- Bollinger Bands
- ATR (Average True Range)

### Step 3: Model Configuration

Configure your machine learning model:
- **Architecture**: TCN (Temporal Convolutional Network)
- **Hidden Channels**: [32, 64, 128]
- **Kernel Size**: 3
- **Dropout**: 0.2

### Step 4: Risk Map

Define risk management parameters:
- **Neutral Zone**: Range where no trading occurs (e.g., -0.001 to 0.001)
- **Position Scaler**: How to scale positions (inverse volatility or fixed)
- **Max Exposure**: Maximum position size (0.0 to 1.0)

### Step 5: Save Strategy

Click "Save Strategy" to create your strategy.

## Training a Model

Once you have a strategy, train a model on historical data.

### Prerequisites

- A strategy must exist
- Historical data must be ingested for the selected symbols

### Training Process

1. Navigate to "Models" section
2. Select your strategy
3. Click "Train Model"
4. Configure training period:
   - Start date
   - End date
5. Click "Start Training"

### Monitoring Training

- Training progress is shown in real-time
- Loss curves (train and validation) update live
- Training may take several minutes to hours depending on data size

### Training Results

After training completes, you'll see:
- Training metrics (loss, accuracy)
- Validation metrics
- Model version number
- Training date and time

## Running a Backtest

Backtest your strategy and model on historical data.

### Single Backtest

1. Navigate to "Backtests" section
2. Click "New Backtest"
3. Configure backtest:
   - Select strategy
   - Select model (optional)
   - Choose date range
   - Set initial capital
   - Configure commission and slippage rates
4. Click "Run Backtest"

### Walk-Forward Backtest

For more robust evaluation:

1. Enable "Walk-Forward Backtest"
2. Configure windows:
   - **Train Window**: Days for training (e.g., 365)
   - **Test Window**: Days for testing (e.g., 90)
   - **Step Size**: Days between retrains (e.g., 30)
3. Run backtest

### Backtest Results

After completion, view:
- **Performance Metrics**:
  - Total Return
  - Sharpe Ratio
  - Maximum Drawdown
  - Win Rate
  - Profit Factor
- **Equity Curve**: Visual chart of portfolio value over time
- **Trade Log**: Detailed list of all trades
- **Drawdown Analysis**: Periods of losses

## Paper Trading

Simulate live trading without real money.

### Starting a Paper Trading Session

1. Navigate to "Paper Trading" section
2. Click "New Session"
3. Configure session:
   - Select strategy
   - Select model (optional)
   - Set initial capital
4. Click "Start Session"

### Monitoring a Session

During an active session, you can view:
- **Real-time Metrics**:
  - Current Equity
  - Today's P&L
  - Total Return
  - Sharpe Ratio
  - Max Drawdown
- **Open Positions**: Current holdings with unrealized P&L
- **Order History**: All placed and executed orders
- **Equity Chart**: Real-time portfolio value

### Session Controls

- **Pause**: Temporarily pause trading
- **Resume**: Resume a paused session
- **Stop**: End the session permanently

### Closing Positions

1. Navigate to "Positions" tab
2. Find the position you want to close
3. Click "Close" button
4. Confirm the action

### Canceling Orders

1. Navigate to "Orders" tab
2. Find pending orders
3. Click "Cancel" button
4. Confirm the action

## Data Management

### Ingesting Market Data

1. Navigate to "Data" section
2. Select "Ingest Data"
3. Configure:
   - Symbol (e.g., AAPL)
   - Date range
   - Interval (1d, 1h, etc.)
4. Click "Ingest"

Data ingestion runs in the background. Progress is shown in real-time.

### Viewing Data

1. Navigate to "Data" section
2. Select symbol
3. Choose date range
4. View OHLCV data in table format

## Best Practices

### Strategy Development

1. **Start Simple**: Begin with basic indicators and simple models
2. **Test Thoroughly**: Always backtest before paper trading
3. **Use Walk-Forward**: Walk-forward backtests provide more realistic performance estimates
4. **Monitor Metrics**: Pay attention to Sharpe ratio and max drawdown

### Risk Management

1. **Set Appropriate Neutral Zones**: Too wide reduces trades, too narrow increases noise
2. **Use Inverse Volatility**: Helps manage risk across different market conditions
3. **Limit Exposure**: Never risk more than you can afford to lose
4. **Review Regularly**: Monitor performance and adjust parameters

### Model Training

1. **Use Sufficient Data**: At least 1-2 years of data for daily strategies
2. **Validate Properly**: Ensure validation set comes after training set (no lookahead)
3. **Monitor Overfitting**: Watch for large gap between train and validation loss
4. **Version Models**: Keep track of different model versions

## Troubleshooting

### Backtest Fails

- Check if data exists for the selected date range
- Verify strategy configuration is valid
- Check error message for specific issues

### Model Training Fails

- Ensure sufficient data is available
- Verify data quality (no missing values)
- Check GPU availability (if using GPU)

### Paper Trading Not Working

- Verify session is in "active" status
- Check if strategy and model are valid
- Ensure data is up to date

## Getting Help

For more help:
- Check the [API Documentation](/docs) for technical details
- Review [Anti-Leak Guarantees](ANTI_LEAK_GUARANTEES.md) for understanding backtesting
- Open an issue on GitHub for bugs or feature requests
