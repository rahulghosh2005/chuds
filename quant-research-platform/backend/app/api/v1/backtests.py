"""
API endpoints for backtest management.
"""
import logging
from typing import List, Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.backtest import Backtest, BacktestTrade, EquitySnapshot
from app.models.strategy import Strategy
from app.models.user import User
from app.schemas.backtest import (
    BacktestCreate,
    BacktestResponse,
    TradeResponse,
    EquitySnapshotResponse,
    BacktestMetrics
)
from app.auth.routes import get_current_user
from workers.backtest_tasks import run_backtest_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.post("/", response_model=BacktestResponse, status_code=status.HTTP_201_CREATED)
async def create_backtest(
    backtest_create: BacktestCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Create a new backtest.
    
    Args:
        backtest_create: Backtest configuration
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Created backtest record
        
    Raises:
        HTTPException: 404 if strategy not found, 400 if validation fails
    """
    # Verify strategy exists and belongs to user
    strategy = db.query(Strategy).filter(
        Strategy.id == backtest_create.strategy_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not strategy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Strategy {backtest_create.strategy_id} not found"
        )
    
    # Verify model if provided
    if backtest_create.model_id:
        from app.models.model import Model
        model = db.query(Model).join(Strategy).filter(
            Model.id == backtest_create.model_id,
            Model.strategy_id == backtest_create.strategy_id,
            Strategy.user_id == current_user.id
        ).first()
        
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model {backtest_create.model_id} not found or not associated with strategy"
            )
        
        if model.status != "trained":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Model {backtest_create.model_id} is not trained (status: {model.status})"
            )
    
    # Validate dates
    if backtest_create.start_date >= backtest_create.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Start date must be before end date"
        )
    
    try:
        # Build config dict
        config = {
            "execution_config": backtest_create.execution_config or {
                "commission_rate": 0.001,
                "slippage_rate": 0.0005,
                "commission_type": "percentage"
            },
            "risk_map_config": backtest_create.risk_map_config or {
                "neutral_zone": (-0.001, 0.001),
                "position_scaler": "inverse_volatility",
                "max_exposure": 1.0,
                "max_turnover_per_day": None,
                "volatility_window": 20
            }
        }
        
        if backtest_create.walk_forward:
            config["walk_forward"] = backtest_create.walk_forward.model_dump()
        
        # Create backtest record
        backtest = Backtest(
            strategy_id=backtest_create.strategy_id,
            model_id=backtest_create.model_id,
            config=config,
            start_date=backtest_create.start_date,
            end_date=backtest_create.end_date,
            initial_capital=backtest_create.initial_capital,
            status="queued"
        )
        
        db.add(backtest)
        db.commit()
        db.refresh(backtest)
        
        logger.info(f"Created backtest {backtest.id} for strategy {backtest_create.strategy_id}")
        
        # Trigger Celery task to run backtest
        try:
            task = run_backtest_task.delay(str(backtest.id))
            logger.info(f"Triggered backtest task {task.id} for backtest {backtest.id}")
        except Exception as e:
            logger.error(f"Failed to trigger backtest task: {e}", exc_info=True)
            # Update backtest status to error
            backtest.status = "error"
            backtest.error_message = f"Failed to trigger task: {str(e)}"
            db.commit()
        
        return backtest
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create backtest: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create backtest: {str(e)}"
        )


@router.get("/", response_model=List[BacktestResponse])
async def list_backtests(
    strategy_id: UUID = None,
    status_filter: str = None,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """
    List backtests, optionally filtered by strategy or status.
    
    Args:
        strategy_id: Optional strategy ID to filter by
        status_filter: Optional status to filter by (queued, running, completed, error)
        current_user: Current authenticated user
        db: Database session
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        List of backtests
    """
    query = db.query(Backtest).join(Strategy).filter(Strategy.user_id == current_user.id)
    
    if strategy_id:
        query = query.filter(Backtest.strategy_id == strategy_id)
    
    if status_filter:
        query = query.filter(Backtest.status == status_filter)
    
    backtests = query.order_by(desc(Backtest.created_at)).offset(skip).limit(limit).all()
    
    return backtests


@router.get("/{backtest_id}", response_model=BacktestResponse)
async def get_backtest(
    backtest_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Get a specific backtest by ID.
    
    Args:
        backtest_id: Backtest UUID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Backtest details
        
    Raises:
        HTTPException: 404 if backtest not found
    """
    backtest = db.query(Backtest).join(Strategy).filter(
        Backtest.id == backtest_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not backtest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Backtest {backtest_id} not found"
        )
    
    return backtest


@router.get("/{backtest_id}/trades", response_model=List[TradeResponse])
async def get_backtest_trades(
    backtest_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 1000
):
    """
    Get trades for a specific backtest.
    
    Args:
        backtest_id: Backtest UUID
        current_user: Current authenticated user
        db: Database session
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        List of trades
        
    Raises:
        HTTPException: 404 if backtest not found
    """
    # Verify backtest exists and belongs to user
    backtest = db.query(Backtest).join(Strategy).filter(
        Backtest.id == backtest_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not backtest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Backtest {backtest_id} not found"
        )
    
    trades = db.query(BacktestTrade).filter(
        BacktestTrade.backtest_id == backtest_id
    ).order_by(BacktestTrade.timestamp).offset(skip).limit(limit).all()
    
    return trades


@router.get("/{backtest_id}/equity", response_model=List[EquitySnapshotResponse])
async def get_backtest_equity(
    backtest_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 10000
):
    """
    Get equity curve for a specific backtest.
    
    Args:
        backtest_id: Backtest UUID
        current_user: Current authenticated user
        db: Database session
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        List of equity snapshots
        
    Raises:
        HTTPException: 404 if backtest not found
    """
    # Verify backtest exists and belongs to user
    backtest = db.query(Backtest).join(Strategy).filter(
        Backtest.id == backtest_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not backtest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Backtest {backtest_id} not found"
        )
    
    snapshots = db.query(EquitySnapshot).filter(
        EquitySnapshot.backtest_id == backtest_id
    ).order_by(EquitySnapshot.timestamp).offset(skip).limit(limit).all()
    
    return snapshots
