"""
Backtesting engine for simulating trading strategies.
"""
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import numpy as np
import pandas as pd

from backtesting.risk_map import RiskMapPolicy
from backtesting.execution import ExecutionSimulator

logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Backtesting engine that simulates trading strategy execution.
    """
    
    def __init__(
        self,
        initial_capital: float,
        risk_map: RiskMapPolicy,
        execution_simulator: ExecutionSimulator,
        model: Any = None,  # Trained model for predictions
        scaler: Any = None,  # Feature scaler
        lookback_window: int = 64
    ):
        """
        Initialize backtest engine.
        
        Args:
            initial_capital: Starting capital
            risk_map: RiskMapPolicy instance
            execution_simulator: ExecutionSimulator instance
            model: Trained model for predictions (optional, can be set later)
            scaler: Feature scaler (optional)
            lookback_window: Number of bars to use for prediction (default: 64)
        """
        self.initial_capital = initial_capital
        self.risk_map = risk_map
        self.execution_simulator = execution_simulator
        self.model = model
        self.scaler = scaler
        self.lookback_window = lookback_window
        
        # State variables
        self.cash = initial_capital
        self.positions: Dict[str, float] = {}  # symbol -> quantity
        self.entry_prices: Dict[str, float] = {}  # symbol -> average entry price
        self.equity_curve: List[Dict[str, Any]] = []
        self.trades: List[Dict[str, Any]] = []
        self.current_equity = initial_capital
        
        logger.info(f"BacktestEngine initialized with initial capital: ${initial_capital:,.2f}")
    
    def reset(self):
        """Reset engine state for new backtest."""
        self.cash = self.initial_capital
        self.positions = {}
        self.entry_prices = {}
        self.equity_curve = []
        self.trades = []
        self.current_equity = self.initial_capital
        logger.info("BacktestEngine state reset")
    
    def _calculate_portfolio_value(self, prices: Dict[str, float]) -> float:
        """
        Calculate current portfolio value (cash + positions value).
        
        Args:
            prices: Dictionary of symbol -> current price
            
        Returns:
            Total portfolio value
        """
        portfolio_value = self.cash
        
        for symbol, quantity in self.positions.items():
            if symbol in prices and quantity != 0:
                portfolio_value += quantity * prices[symbol]
        
        return portfolio_value
    
    def _get_current_position(self, symbol: str) -> float:
        """Get current position for a symbol."""
        return self.positions.get(symbol, 0.0)
    
    def _update_position(self, symbol: str, quantity_change: float):
        """Update position for a symbol."""
        current = self.positions.get(symbol, 0.0)
        new_position = current + quantity_change
        
        if abs(new_position) < 1e-6:  # Essentially zero
            self.positions[symbol] = 0.0
        else:
            self.positions[symbol] = new_position
    
    def run(
        self,
        features_df: pd.DataFrame,
        ohlcv_df: pd.DataFrame,
        model: Optional[Any] = None,
        scaler: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Run backtest simulation.
        
        Event loop:
        1. Iterate through timestamps
        2. For each timestamp:
           a. Get 64-bar history
           b. Get model prediction
           c. Apply risk map to get target signal
           d. Generate orders if position needs to change
           e. Execute orders
           f. Record equity snapshot
        
        Args:
            features_df: DataFrame with engineered features (must have 'timestamp' column)
            ohlcv_df: DataFrame with OHLCV data (must have 'symbol', 'timestamp', 'close', 'volume')
            model: Trained model (optional, uses self.model if not provided)
            scaler: Feature scaler (optional, uses self.scaler if not provided)
            
        Returns:
            Dictionary with backtest results and state
        """
        # Use provided model/scaler or fallback to instance variables
        if model is not None:
            self.model = model
        if scaler is not None:
            self.scaler = scaler
        
        if self.model is None:
            raise ValueError("Model must be provided either in __init__ or run() method")
        
        # Reset state
        self.reset()
        
        logger.info("Starting backtest simulation")
        
        # Sort dataframes by timestamp
        features_df = features_df.sort_values('timestamp').reset_index(drop=True)
        ohlcv_df = ohlcv_df.sort_values(['symbol', 'timestamp']).reset_index(drop=True)
        
        # Get unique timestamps
        timestamps = sorted(features_df['timestamp'].unique())
        symbols = ohlcv_df['symbol'].unique()
        
        logger.info(f"Backtesting over {len(timestamps)} timestamps for symbols: {symbols}")
        
        # Track last prices for each symbol
        last_prices: Dict[str, float] = {}
        
        # Event loop: iterate through timestamps
        for i, timestamp in enumerate(timestamps):
            if i < self.lookback_window:
                # Not enough history yet, skip
                continue
            
            # Get current data for this timestamp
            current_features = features_df[features_df['timestamp'] == timestamp].copy()
            current_ohlcv = ohlcv_df[ohlcv_df['timestamp'] == timestamp].copy()
            
            if current_features.empty or current_ohlcv.empty:
                continue
            
            # Process each symbol
            current_prices: Dict[str, float] = {}
            
            for symbol in symbols:
                symbol_data = current_ohlcv[current_ohlcv['symbol'] == symbol]
                if symbol_data.empty:
                    continue
                
                current_price = float(symbol_data.iloc[0]['close'])
                current_prices[symbol] = current_price
                last_prices[symbol] = current_price
                
                # Get historical features for this symbol (lookback_window bars)
                symbol_features = features_df[
                    (features_df['symbol'] == symbol) & 
                    (features_df['timestamp'] <= timestamp)
                ].tail(self.lookback_window)
                
                if len(symbol_features) < self.lookback_window:
                    # Not enough history
                    continue
                
                # Extract feature columns (exclude timestamp and symbol)
                feature_cols = [
                    'returns', 'volume_scaled', 'rsi_14', 'macd', 'macd_signal',
                    'bb_upper', 'bb_lower', 'atr_14',
                    'hour_sin', 'hour_cos', 'day_sin', 'day_cos'
                ]
                
                if not all(col in symbol_features.columns for col in feature_cols):
                    continue
                
                # Prepare window for model prediction
                feature_array = symbol_features[feature_cols].values
                
                # Normalize if scaler provided
                if self.scaler is not None:
                    original_shape = feature_array.shape
                    feature_array_2d = feature_array.reshape(-1, feature_array.shape[-1])
                    feature_array_2d = self.scaler.transform(feature_array_2d)
                    feature_array = feature_array_2d.reshape(original_shape)
                
                # Convert to tensor and predict
                import torch
                with torch.no_grad():
                    window_tensor = torch.FloatTensor(feature_array).unsqueeze(0)  # [1, seq_len, features]
                    prediction = self.model(window_tensor)
                    
                    # Handle model output (could be distribution or single value)
                    if isinstance(prediction, torch.Tensor):
                        prediction = prediction.cpu().numpy()
                        if prediction.shape[1] == 2:
                            # Distribution output - use first value (mean)
                            forecast = float(prediction[0, 0])
                        else:
                            forecast = float(prediction[0])
                    else:
                        forecast = float(prediction)
                
                # Get current position
                current_position = self._get_current_position(symbol)
                
                # Calculate volatility for risk map (use recent returns)
                recent_returns = symbol_features['returns'].tail(self.risk_map.volatility_window)
                volatility = float(recent_returns.std()) if len(recent_returns) > 1 else 0.02
                
                # Apply risk map to get target signal
                target_signal = self.risk_map.apply(
                    forecast=forecast,
                    current_position=current_position,
                    volatility=volatility,
                    price=current_price
                )
                
                # Calculate target quantity (as fraction of portfolio)
                portfolio_value = self._calculate_portfolio_value(current_prices)
                target_notional = target_signal * portfolio_value * self.risk_map.max_exposure
                target_quantity = target_notional / current_price if current_price > 0 else 0
                current_quantity = current_position
                
                # Generate order if position needs to change
                quantity_change = target_quantity - current_quantity
                
                if abs(quantity_change) > 1e-6:  # Significant change
                    # Determine order side
                    if quantity_change > 0:
                        side = 'buy'
                        order_quantity = quantity_change
                    else:
                        side = 'sell'
                        order_quantity = abs(quantity_change)
                    
                    # Create order
                    order = {
                        'symbol': symbol,
                        'side': side,
                        'quantity': order_quantity,
                        'timestamp': timestamp
                    }
                    
                    # Execute order
                    execution_result = self.execution_simulator.simulate_order(
                        order=order,
                        current_price=current_price,
                        cash=self.cash
                    )
                    
                    if execution_result['filled']:
                        # Calculate PnL if closing/reducing position
                        pnl = 0.0
                        if symbol in self.entry_prices and current_quantity != 0:
                            # Calculate realized PnL
                            if side == 'sell' and current_quantity > 0:
                                # Closing/reducing long position
                                exit_quantity = min(execution_result['filled_quantity'], abs(current_quantity))
                                entry_price = self.entry_prices.get(symbol, execution_result['filled_price'])
                                pnl = (execution_result['filled_price'] - entry_price) * exit_quantity
                            elif side == 'buy' and current_quantity < 0:
                                # Closing/reducing short position
                                exit_quantity = min(execution_result['filled_quantity'], abs(current_quantity))
                                entry_price = self.entry_prices.get(symbol, execution_result['filled_price'])
                                pnl = (entry_price - execution_result['filled_price']) * exit_quantity
                        
                        # Update cash and position
                        self.cash += execution_result['cash_change']
                        
                        quantity_change_actual = (
                            execution_result['filled_quantity'] if side == 'buy' 
                            else -execution_result['filled_quantity']
                        )
                        old_position = current_quantity
                        self._update_position(symbol, quantity_change_actual)
                        new_position = self._get_current_position(symbol)
                        
                        # Update average entry price
                        if new_position != 0:
                            if old_position == 0:
                                # Opening new position
                                self.entry_prices[symbol] = execution_result['filled_price']
                            elif (old_position > 0 and side == 'buy') or (old_position < 0 and side == 'sell'):
                                # Adding to position - update weighted average entry price
                                old_notional = abs(old_position) * self.entry_prices.get(symbol, execution_result['filled_price'])
                                new_notional = execution_result['filled_quantity'] * execution_result['filled_price']
                                total_notional = old_notional + new_notional
                                total_quantity = abs(new_position)
                                if total_quantity > 0:
                                    self.entry_prices[symbol] = total_notional / total_quantity
                            # If reducing position, don't change entry price
                        else:
                            # Position closed, remove entry price
                            if symbol in self.entry_prices:
                                del self.entry_prices[symbol]
                        
                        # Record trade
                        trade = {
                            'symbol': symbol,
                            'timestamp': timestamp,
                            'side': side,
                            'quantity': execution_result['filled_quantity'],
                            'price': execution_result['filled_price'],
                            'commission': execution_result['commission'],
                            'slippage': execution_result['slippage'],
                            'pnl': pnl - execution_result['commission'] - execution_result['slippage'],  # Net PnL after costs
                            'position_before': old_position,
                            'position_after': new_position
                        }
                        self.trades.append(trade)
            
            # Record equity snapshot
            portfolio_value = self._calculate_portfolio_value(current_prices)
            self.current_equity = portfolio_value
            
            equity_snapshot = {
                'timestamp': timestamp,
                'equity': portfolio_value,
                'cash': self.cash,
                'positions': self.positions.copy()
            }
            self.equity_curve.append(equity_snapshot)
            
            # Log progress every 100 timestamps
            if (i + 1) % 100 == 0:
                logger.info(f"Progress: {i+1}/{len(timestamps)}, Equity: ${portfolio_value:,.2f}")
        
        logger.info(f"Backtest completed: {len(self.trades)} trades, Final equity: ${self.current_equity:,.2f}")
        
        # Compile results
        results = {
            'initial_capital': self.initial_capital,
            'final_equity': self.current_equity,
            'total_return': (self.current_equity - self.initial_capital) / self.initial_capital,
            'num_trades': len(self.trades),
            'trades': self.trades,
            'equity_curve': self.equity_curve,
            'final_positions': self.positions.copy(),
            'final_cash': self.cash
        }
        
        return results
