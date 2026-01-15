"""
Pydantic schemas for backtesting.
"""
from datetime import datetime
from typing import Optional, Dict, Any, List
from uuid import UUID
from decimal import Decimal

from pydantic import BaseModel, Field, ConfigDict


class WalkForwardConfig(BaseModel):
    """Configuration for walk-forward backtesting."""
    train_window_days: int = Field(..., gt=0, description="Training window size in days")
    test_window_days: int = Field(..., gt=0, description="Test window size in days")
    step_size_days: int = Field(..., gt=0, description="Step size for sliding window in days")


class BacktestConfig(BaseModel):
    """Configuration for backtest execution."""
    strategy_id: UUID = Field(..., description="Strategy ID to backtest")
    model_id: Optional[UUID] = Field(None, description="Model ID to use (optional)")
    start_date: datetime = Field(..., description="Backtest start date")
    end_date: datetime = Field(..., description="Backtest end date")
    initial_capital: Decimal = Field(..., gt=0, description="Initial capital")
    walk_forward: Optional[WalkForwardConfig] = Field(None, description="Walk-forward configuration (optional)")
    execution_config: Dict[str, Any] = Field(
        default_factory=lambda: {
            "commission_rate": 0.001,
            "slippage_rate": 0.0005,
            "commission_type": "percentage"
        },
        description="Execution simulator configuration"
    )
    risk_map_config: Dict[str, Any] = Field(
        default_factory=lambda: {
            "neutral_zone": (-0.001, 0.001),
            "position_scaler": "inverse_volatility",
            "max_exposure": 1.0,
            "max_turnover_per_day": None,
            "volatility_window": 20
        },
        description="Risk map configuration"
    )


class BacktestMetrics(BaseModel):
    """Backtest performance metrics."""
    total_return: float = Field(..., description="Total return")
    annualized_return: float = Field(..., description="Annualized return")
    sharpe_ratio: float = Field(..., description="Sharpe ratio")
    max_drawdown: float = Field(..., description="Maximum drawdown")
    max_drawdown_period: int = Field(..., description="Period of maximum drawdown")
    win_rate: float = Field(..., description="Win rate")
    num_wins: int = Field(..., description="Number of winning trades")
    num_losses: int = Field(..., description="Number of losing trades")
    profit_factor: Optional[float] = Field(None, description="Profit factor")
    num_trades: int = Field(..., description="Total number of trades")
    final_equity: float = Field(..., description="Final equity value")
    initial_capital: float = Field(..., description="Initial capital")


class BacktestResponse(BaseModel):
    """Response model for backtest."""
    id: UUID
    strategy_id: UUID
    model_id: Optional[UUID]
    config: Dict[str, Any]
    start_date: datetime
    end_date: datetime
    initial_capital: Decimal
    final_equity: Optional[Decimal]
    metrics: Optional[Dict[str, Any]]  # Stored as JSONB, can be parsed to BacktestMetrics if needed
    status: str
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]
    
    model_config = ConfigDict(from_attributes=True)


class BacktestCreate(BaseModel):
    """Request model for creating a backtest."""
    strategy_id: UUID
    model_id: Optional[UUID] = None
    start_date: datetime
    end_date: datetime
    initial_capital: Decimal = Field(..., gt=0)
    walk_forward: Optional[WalkForwardConfig] = None
    execution_config: Optional[Dict[str, Any]] = None
    risk_map_config: Optional[Dict[str, Any]] = None


class TradeResponse(BaseModel):
    """Response model for a trade."""
    id: int
    symbol: str
    timestamp: datetime
    side: str
    quantity: Decimal
    price: Decimal
    commission: Decimal
    slippage: Decimal
    pnl: Optional[Decimal]
    position_before: Decimal
    position_after: Decimal
    
    model_config = ConfigDict(from_attributes=True)


class EquitySnapshotResponse(BaseModel):
    """Response model for equity snapshot."""
    id: int
    timestamp: datetime
    equity: Decimal
    positions: Dict[str, Any]
    
    model_config = ConfigDict(from_attributes=True)
