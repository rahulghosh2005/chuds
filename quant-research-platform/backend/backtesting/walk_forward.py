"""
Walk-forward backtesting with strict anti-leakage validation.
"""
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

from backtesting.engine import BacktestEngine
from backtesting.metrics import calculate_all_metrics
from backtesting.risk_map import RiskMapPolicy
from backtesting.execution import ExecutionSimulator

logger = logging.getLogger(__name__)


class WalkForwardBacktest:
    """
    Walk-forward backtesting system that trains models and tests them on out-of-sample data.
    
    Walk-forward backtesting:
    1. Define train/test window sizes
    2. Start with initial training window
    3. Train model on training data
    4. Test model on immediately following test data
    5. Slide forward and repeat
    
    This ensures models are only tested on data they haven't seen during training,
    providing realistic performance estimates.
    """
    
    def __init__(
        self,
        train_window_days: int,
        test_window_days: int,
        step_size_days: int,
        initial_capital: float,
        risk_map_config: Dict[str, Any],
        execution_config: Dict[str, Any]
    ):
        """
        Initialize walk-forward backtest.
        
        Args:
            train_window_days: Number of days for training window
            test_window_days: Number of days for test window
            step_size_days: Number of days to step forward each iteration
            initial_capital: Starting capital for each test period
            risk_map_config: Configuration for RiskMapPolicy
            execution_config: Configuration for ExecutionSimulator
        """
        self.train_window_days = train_window_days
        self.test_window_days = test_window_days
        self.step_size_days = step_size_days
        self.initial_capital = initial_capital
        self.risk_map_config = risk_map_config
        self.execution_config = execution_config
        
        logger.info(f"WalkForwardBacktest initialized: train={train_window_days}d, test={test_window_days}d, step={step_size_days}d")
    
    def _create_windows(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Tuple[datetime, datetime, datetime, datetime]]:
        """
        Create train/test window pairs with strict temporal ordering.
        
        Args:
            start_date: Overall start date
            end_date: Overall end date
            
        Returns:
            List of tuples: (train_start, train_end, test_start, test_end)
            Each tuple represents one walk-forward iteration
        """
        windows = []
        current_start = start_date
        
        while current_start < end_date:
            train_start = current_start
            train_end = train_start + timedelta(days=self.train_window_days)
            test_start = train_end  # Test starts immediately after training ends
            test_end = test_start + timedelta(days=self.test_window_days)
            
            # Check if we have enough data
            if test_end > end_date:
                break
            
            windows.append((train_start, train_end, test_start, test_end))
            
            # Step forward
            current_start = current_start + timedelta(days=self.step_size_days)
        
        logger.info(f"Created {len(windows)} walk-forward windows")
        return windows
    
    def run(
        self,
        ohlcv_df: pd.DataFrame,
        features_df: pd.DataFrame,
        model_factory: callable,  # Function that returns a model trained on data
        train_pipeline: Optional[Any] = None  # Optional training pipeline
    ) -> Dict[str, Any]:
        """
        Run walk-forward backtest.
        
        Loop:
        1. Define train/test windows
        2. For each window:
           a. Extract training data
           b. Extract test data
           c. Train model (if model_factory provided)
           d. Run backtest on test data
           e. Calculate metrics
        3. Aggregate results across all windows
        
        Args:
            ohlcv_df: DataFrame with OHLCV data
            features_df: DataFrame with engineered features
            model_factory: Function(train_data) -> trained_model, or None to use provided models
            train_pipeline: Optional training pipeline instance
            
        Returns:
            Dictionary with aggregated results and per-window results
        """
        logger.info("=" * 80)
        logger.info("Starting Walk-Forward Backtest")
        logger.info("=" * 80)
        
        # Get date range
        timestamps = pd.to_datetime(ohlcv_df['timestamp'])
        start_date = timestamps.min().to_pydatetime()
        end_date = timestamps.max().to_pydatetime()
        
        logger.info(f"Data range: {start_date.date()} to {end_date.date()}")
        
        # Create windows
        windows = self._create_windows(start_date, end_date)
        
        if not windows:
            raise ValueError("No valid windows created. Check date range and window sizes.")
        
        # Store results for each window
        window_results = []
        all_trades = []
        all_equity_curves = []
        
        # Anti-leakage validation storage
        validation_checks = []
        
        # Process each window
        for i, (train_start, train_end, test_start, test_end) in enumerate(windows):
            logger.info(f"\n{'=' * 80}")
            logger.info(f"Window {i + 1}/{len(windows)}")
            logger.info(f"Train: {train_start.date()} to {train_end.date()}")
            logger.info(f"Test:  {test_start.date()} to {test_end.date()}")
            logger.info(f"{'=' * 80}")
            
            # Anti-leakage validation: train_end must be < test_start
            assert train_end <= test_start, (
                f"Temporal leakage detected in window {i+1}: "
                f"train_end ({train_end.date()}) > test_start ({test_start.date()})"
            )
            validation_checks.append({
                'window': i + 1,
                'train_end': train_end,
                'test_start': test_start,
                'valid': train_end <= test_start
            })
            
            # Extract training data
            train_mask = (features_df['timestamp'] >= train_start) & (features_df['timestamp'] < train_end)
            train_features = features_df[train_mask].copy()
            train_ohlcv = ohlcv_df[
                (ohlcv_df['timestamp'] >= train_start) & (ohlcv_df['timestamp'] < train_end)
            ].copy()
            
            # Extract test data
            test_mask = (features_df['timestamp'] >= test_start) & (features_df['timestamp'] < test_end)
            test_features = features_df[test_mask].copy()
            test_ohlcv = ohlcv_df[
                (ohlcv_df['timestamp'] >= test_start) & (ohlcv_df['timestamp'] < test_end)
            ].copy()
            
            if train_features.empty or test_features.empty:
                logger.warning(f"Window {i+1}: Skipping due to insufficient data")
                continue
            
            logger.info(f"Training data: {len(train_features)} rows")
            logger.info(f"Test data: {len(test_features)} rows")
            
            # Train model for this window
            logger.info(f"Training model for window {i+1}")
            try:
                if model_factory:
                    model = model_factory(train_features, train_ohlcv)
                elif train_pipeline:
                    # Use training pipeline
                    # This would need to be implemented based on your training pipeline
                    model = None  # Placeholder
                    logger.warning("Training pipeline integration not yet implemented")
                else:
                    raise ValueError("Either model_factory or train_pipeline must be provided")
                
                if model is None:
                    logger.warning(f"Window {i+1}: Model training returned None, skipping")
                    continue
                    
            except Exception as e:
                logger.error(f"Window {i+1}: Model training failed: {e}", exc_info=True)
                continue
            
            # Create risk map and execution simulator for this window
            risk_map = RiskMapPolicy(**self.risk_map_config)
            execution_simulator = ExecutionSimulator(**self.execution_config)
            
            # Initialize backtest engine
            backtest_engine = BacktestEngine(
                initial_capital=self.initial_capital,
                risk_map=risk_map,
                execution_simulator=execution_simulator,
                model=model,
                lookback_window=64
            )
            
            # Run backtest on test data
            logger.info(f"Running backtest for window {i+1}")
            try:
                backtest_results = backtest_engine.run(
                    features_df=test_features,
                    ohlcv_df=test_ohlcv
                )
                
                # Calculate metrics
                metrics = calculate_all_metrics(
                    equity_curve=backtest_results['equity_curve'],
                    trades=backtest_results['trades'],
                    initial_capital=self.initial_capital
                )
                
                # Store window results
                window_result = {
                    'window': i + 1,
                    'train_start': train_start,
                    'train_end': train_end,
                    'test_start': test_start,
                    'test_end': test_end,
                    'metrics': metrics,
                    'num_trades': len(backtest_results['trades']),
                    'final_equity': backtest_results['final_equity'],
                    'trades': backtest_results['trades']
                }
                window_results.append(window_result)
                
                all_trades.extend(backtest_results['trades'])
                all_equity_curves.extend(backtest_results['equity_curve'])
                
                logger.info(f"Window {i+1} completed: Return={metrics['total_return']:.2%}, Sharpe={metrics['sharpe_ratio']:.2f}")
                
            except Exception as e:
                logger.error(f"Window {i+1}: Backtest failed: {e}", exc_info=True)
                continue
        
        # Verify all anti-leakage checks passed
        all_valid = all(check['valid'] for check in validation_checks)
        assert all_valid, (
            f"Anti-leakage validation failed! "
            f"{sum(1 for c in validation_checks if not c['valid'])} windows have temporal leakage"
        )
        logger.info(f"✓ Anti-leakage validation passed for all {len(validation_checks)} windows")
        
        # Aggregate results across all windows
        logger.info("\n" + "=" * 80)
        logger.info("Aggregating Results")
        logger.info("=" * 80)
        
        if not window_results:
            logger.warning("No valid window results to aggregate")
            return {
                'window_results': [],
                'aggregated_metrics': {},
                'total_trades': 0,
                'validation_checks': validation_checks
            }
        
        # Calculate aggregated metrics
        aggregated_metrics = calculate_all_metrics(
            equity_curve=all_equity_curves,
            trades=all_trades,
            initial_capital=self.initial_capital
        )
        
        # Calculate per-window statistics
        window_returns = [r['metrics']['total_return'] for r in window_results]
        window_sharpes = [r['metrics']['sharpe_ratio'] for r in window_results]
        
        aggregated_metrics.update({
            'avg_window_return': float(np.mean(window_returns)),
            'std_window_return': float(np.std(window_returns)),
            'avg_window_sharpe': float(np.mean(window_sharpes)),
            'num_windows': len(window_results),
            'winning_windows': sum(1 for r in window_returns if r > 0),
            'losing_windows': sum(1 for r in window_returns if r <= 0)
        })
        
        logger.info(f"Aggregated Metrics:")
        logger.info(f"  Total Return: {aggregated_metrics['total_return']:.2%}")
        logger.info(f"  Sharpe Ratio: {aggregated_metrics['sharpe_ratio']:.2f}")
        logger.info(f"  Max Drawdown: {aggregated_metrics['max_drawdown']:.2%}")
        logger.info(f"  Win Rate: {aggregated_metrics['win_rate']:.2%}")
        logger.info(f"  Total Trades: {aggregated_metrics['num_trades']}")
        
        results = {
            'window_results': window_results,
            'aggregated_metrics': aggregated_metrics,
            'all_trades': all_trades,
            'all_equity_curves': all_equity_curves,
            'validation_checks': validation_checks,
            'total_windows': len(windows),
            'valid_windows': len(window_results)
        }
        
        return results
