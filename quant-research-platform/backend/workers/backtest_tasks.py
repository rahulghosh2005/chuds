"""
Celery tasks for backtesting.
"""
import logging
from typing import Dict, Any
from datetime import datetime
import uuid

from sqlalchemy.orm import Session
from celery import Task
import pandas as pd
import torch

from workers.celery_app import celery_app
from app.database import SessionLocal
from app.models.backtest import Backtest, BacktestTrade, EquitySnapshot
from app.models.strategy import Strategy
from app.models.model import Model
from app.services.data_service import DataService
from ml.features.engineering import create_features
from ml.training.datasets import normalize_windows
from backtesting.engine import BacktestEngine
from backtesting.walk_forward import WalkForwardBacktest
from backtesting.metrics import calculate_all_metrics
from backtesting.risk_map import RiskMapPolicy
from backtesting.execution import ExecutionSimulator

logger = logging.getLogger(__name__)


class BacktestTask(Task):
    """Custom task class for backtesting with database session management."""
    
    _db: Session = None
    
    @property
    def db(self):
        """Get or create database session."""
        if self._db is None:
            self._db = SessionLocal()
        return self._db
    
    def after_return(self, *args, **kwargs):
        """Clean up database session after task completion."""
        if self._db is not None:
            self._db.close()
            self._db = None


@celery_app.task(
    bind=True,
    base=BacktestTask,
    name='backtest.run_backtest',
    max_retries=1,
    default_retry_delay=300
)
def run_backtest_task(self, backtest_id: str) -> Dict[str, Any]:
    """
    Run a backtest.
    
    Args:
        self: Task instance (bound task)
        backtest_id: Backtest UUID string
        
    Returns:
        Dictionary with backtest results
        
    Raises:
        Exception: If backtest fails
    """
    task_id = self.request.id
    db = self.db
    
    try:
        logger.info(f"[Task {task_id}] Starting backtest {backtest_id}")
        
        # Update task state
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': 100,
                'status': 'Loading backtest configuration...'
            }
        )
        
        # Load backtest from database
        backtest = db.query(Backtest).filter(Backtest.id == uuid.UUID(backtest_id)).first()
        if not backtest:
            raise ValueError(f"Backtest {backtest_id} not found")
        
        # Update status to running
        backtest.status = "running"
        db.commit()
        
        # Load strategy
        strategy = db.query(Strategy).filter(Strategy.id == backtest.strategy_id).first()
        if not strategy:
            raise ValueError(f"Strategy {backtest.strategy_id} not found")
        
        strategy_config = strategy.config
        
        # Load model if specified
        model_record = None
        model = None
        scaler = None
        
        if backtest.model_id:
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': 10,
                    'total': 100,
                    'status': 'Loading model...'
                }
            )
            
            model_record = db.query(Model).filter(Model.id == backtest.model_id).first()
            if not model_record:
                raise ValueError(f"Model {backtest.model_id} not found")
            
            if model_record.status != "trained":
                raise ValueError(f"Model {backtest.model_id} is not trained (status: {model_record.status})")
            
            # TODO: Load model from S3/MinIO using artifact_path
            # For now, we'll need to reconstruct the model architecture
            # This is a placeholder - actual implementation would:
            # 1. Download model artifact from S3/MinIO
            # 2. Load PyTorch model state
            # 3. Load scaler
            logger.warning(f"Model loading from artifact_path not yet fully implemented")
        
        # Load OHLCV data
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 20,
                'total': 100,
                'status': 'Loading OHLCV data...'
            }
        )
        
        symbols = strategy_config.get('symbols', [])
        timeframe = strategy_config.get('timeframe', '1d')
        
        # Convert timeframe to interval for data service
        interval_map = {
            '1d': '1d',
            '1h': '1h',
            '15m': '15m',
            '5m': '5m'
        }
        interval = interval_map.get(timeframe, '1d')
        
        all_ohlcv = []
        for symbol in symbols:
            ohlcv_data = DataService.get_ohlcv(
                db=db,
                symbol=symbol,
                start_date=backtest.start_date.strftime('%Y-%m-%d'),
                end_date=backtest.end_date.strftime('%Y-%m-%d'),
                interval=interval
            )
            
            if ohlcv_data:
                df = pd.DataFrame(ohlcv_data)
                df['symbol'] = symbol
                all_ohlcv.append(df)
        
        if not all_ohlcv:
            raise ValueError("No OHLCV data found for backtest period")
        
        ohlcv_df = pd.concat(all_ohlcv, ignore_index=True)
        ohlcv_df['timestamp'] = pd.to_datetime(ohlcv_df['timestamp'])
        
        # Engineer features
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 40,
                'total': 100,
                'status': 'Engineering features...'
            }
        )
        
        features_df = pd.DataFrame()
        for symbol in symbols:
            symbol_ohlcv = ohlcv_df[ohlcv_df['symbol'] == symbol].copy()
            if not symbol_ohlcv.empty:
                symbol_features = create_features(symbol_ohlcv, strategy_config.get('feature_config', {}))
                symbol_features['symbol'] = symbol
                features_df = pd.concat([features_df, symbol_features], ignore_index=True)
        
        if features_df.empty:
            raise ValueError("Failed to engineer features")
        
        # Check if walk-forward backtest
        walk_forward_config = backtest.config.get('walk_forward')
        
        if walk_forward_config:
            # Run walk-forward backtest
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': 50,
                    'total': 100,
                    'status': 'Running walk-forward backtest...'
                }
            )
            
            walk_forward = WalkForwardBacktest(
                train_window_days=walk_forward_config['train_window_days'],
                test_window_days=walk_forward_config['test_window_days'],
                step_size_days=walk_forward_config['step_size_days'],
                initial_capital=float(backtest.initial_capital),
                risk_map_config=backtest.config.get('risk_map_config', {}),
                execution_config=backtest.config.get('execution_config', {})
            )
            
            # TODO: Implement model_factory for walk-forward
            # This would train a new model for each window
            # For now, we'll skip walk-forward if no model_factory is provided
            logger.warning("Walk-forward backtest requires model_factory - not yet implemented")
            raise ValueError("Walk-forward backtest requires model training - not yet implemented")
        
        else:
            # Run standard backtest
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': 50,
                    'total': 100,
                    'status': 'Running backtest engine...'
                }
            )
            
            # Create risk map and execution simulator
            risk_map = RiskMapPolicy(**backtest.config.get('risk_map_config', {}))
            execution_simulator = ExecutionSimulator(**backtest.config.get('execution_config', {}))
            
            # Create backtest engine
            engine = BacktestEngine(
                initial_capital=float(backtest.initial_capital),
                risk_map=risk_map,
                execution_simulator=execution_simulator,
                model=model,
                scaler=scaler,
                lookback_window=strategy_config.get('lookback_window', 64)
            )
            
            # Run backtest
            results = engine.run(
                features_df=features_df,
                ohlcv_df=ohlcv_df
            )
            
            # Calculate metrics
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': 90,
                    'total': 100,
                    'status': 'Calculating metrics...'
                }
            )
            
            metrics = calculate_all_metrics(
                equity_curve=results['equity_curve'],
                trades=results['trades'],
                initial_capital=float(backtest.initial_capital)
            )
            
            # Store results in database
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': 95,
                    'total': 100,
                    'status': 'Storing results...'
                }
            )
            
            # Update backtest record
            from decimal import Decimal
            backtest.final_equity = Decimal(str(results['final_equity']))
            backtest.metrics = metrics
            backtest.status = "completed"
            backtest.completed_at = datetime.utcnow()
            db.commit()
            
            # Store trades
            for trade in results['trades']:
                db_trade = BacktestTrade(
                    backtest_id=backtest.id,
                    symbol=trade['symbol'],
                    timestamp=trade['timestamp'],
                    side=trade['side'],
                    quantity=Decimal(str(trade['quantity'])),
                    price=Decimal(str(trade['price'])),
                    commission=Decimal(str(trade['commission'])),
                    slippage=Decimal(str(trade['slippage'])),
                    pnl=Decimal(str(trade['pnl'])) if trade.get('pnl') is not None else None,
                    position_before=Decimal(str(trade['position_before'])),
                    position_after=Decimal(str(trade['position_after']))
                )
                db.add(db_trade)
            
            # Store equity snapshots
            for snapshot in results['equity_curve']:
                db_snapshot = EquitySnapshot(
                    backtest_id=backtest.id,
                    timestamp=snapshot['timestamp'],
                    equity=Decimal(str(snapshot['equity'])),
                    positions=snapshot['positions']
                )
                db.add(db_snapshot)
            
            db.commit()
            
            logger.info(f"[Task {task_id}] Backtest {backtest_id} completed successfully")
            
            result = {
                'backtest_id': backtest_id,
                'status': 'completed',
                'final_equity': float(results['final_equity']),
                'total_return': metrics['total_return'],
                'num_trades': metrics['num_trades'],
                'metrics': metrics
            }
            
            self.update_state(
                state='SUCCESS',
                meta=result
            )
            
            return result
            
    except ValueError as e:
        error_msg = f"Validation error during backtest: {str(e)}"
        logger.error(f"[Task {task_id}] {error_msg}", exc_info=True)
        
        # Update backtest status
        try:
            backtest.status = "error"
            backtest.error_message = error_msg
            db.commit()
        except Exception:
            db.rollback()
        
        self.update_state(
            state='FAILURE',
            meta={
                'backtest_id': backtest_id,
                'error': error_msg,
                'status': 'validation_error'
            }
        )
        raise
        
    except Exception as e:
        error_msg = f"Backtest failed: {str(e)}"
        logger.error(f"[Task {task_id}] {error_msg}", exc_info=True)
        
        # Update backtest status
        retry_count = self.request.retries
        max_retries = self.max_retries
        
        try:
            # Try to load backtest if it wasn't loaded yet
            if 'backtest' not in locals():
                backtest = db.query(Backtest).filter(Backtest.id == uuid.UUID(backtest_id)).first()
            
            if backtest:
                if retry_count >= max_retries:
                    backtest.status = "error"
                    backtest.error_message = error_msg
                db.commit()
        except Exception as db_error:
            logger.error(f"[Task {task_id}] Error updating backtest status: {db_error}")
            db.rollback()
        
        self.update_state(
            state='RETRY' if retry_count < max_retries else 'FAILURE',
            meta={
                'backtest_id': backtest_id if 'backtest_id' in locals() else None,
                'error': error_msg,
                'retry_count': retry_count,
                'status': 'retrying' if retry_count < max_retries else 'failed'
            }
        )
        
        if retry_count < max_retries:
            raise self.retry(exc=e, countdown=300)
        else:
            raise
