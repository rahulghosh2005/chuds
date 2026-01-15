"""
API endpoints for strategy management.
"""
import logging
from typing import List, Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.strategy import Strategy
from app.models.user import User
from app.schemas.strategy import StrategyConfig, StrategyResponse
from app.auth.routes import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.post("/", response_model=StrategyResponse, status_code=status.HTTP_201_CREATED)
async def create_strategy(
    strategy_config: StrategyConfig,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Create a new trading strategy.
    
    Args:
        strategy_config: Strategy configuration
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Created strategy
        
    Raises:
        HTTPException: 400 if validation fails, 500 on database error
    """
    try:
        # Create strategy
        strategy = Strategy(
            user_id=current_user.id,
            name=strategy_config.name,
            description=strategy_config.description,
            config=strategy_config.model_dump(by_alias=True),
            version=1
        )
        
        db.add(strategy)
        db.commit()
        db.refresh(strategy)
        
        logger.info(f"Created strategy {strategy.id} for user {current_user.id}")
        
        return strategy
        
    except IntegrityError as e:
        db.rollback()
        logger.error(f"Failed to create strategy: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create strategy. Check for duplicate names or invalid data."
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Unexpected error creating strategy: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while creating strategy"
        )


@router.get("/", response_model=List[StrategyResponse])
async def list_strategies(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """
    List all strategies for the current user.
    
    Args:
        current_user: Current authenticated user
        db: Database session
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        List of strategies
    """
    strategies = db.query(Strategy).filter(
        Strategy.user_id == current_user.id
    ).offset(skip).limit(limit).all()
    
    return strategies


@router.get("/{strategy_id}", response_model=StrategyResponse)
async def get_strategy(
    strategy_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Get a specific strategy by ID.
    
    Args:
        strategy_id: Strategy UUID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Strategy details
        
    Raises:
        HTTPException: 404 if strategy not found or not owned by user
    """
    strategy = db.query(Strategy).filter(
        Strategy.id == strategy_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not strategy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Strategy {strategy_id} not found"
        )
    
    return strategy


@router.put("/{strategy_id}", response_model=StrategyResponse)
async def update_strategy(
    strategy_id: UUID,
    strategy_config: StrategyConfig,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Update an existing strategy.
    
    Args:
        strategy_id: Strategy UUID
        strategy_config: Updated strategy configuration
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Updated strategy
        
    Raises:
        HTTPException: 404 if strategy not found, 400 if validation fails
    """
    strategy = db.query(Strategy).filter(
        Strategy.id == strategy_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not strategy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Strategy {strategy_id} not found"
        )
    
    try:
        # Update strategy fields
        strategy.name = strategy_config.name
        strategy.description = strategy_config.description
        strategy.config = strategy_config.model_dump(by_alias=True)
        strategy.version += 1  # Increment version on update
        
        db.commit()
        db.refresh(strategy)
        
        logger.info(f"Updated strategy {strategy_id} for user {current_user.id}")
        
        return strategy
        
    except IntegrityError as e:
        db.rollback()
        logger.error(f"Failed to update strategy: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to update strategy. Check for invalid data."
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Unexpected error updating strategy: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while updating strategy"
        )


@router.delete("/{strategy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_strategy(
    strategy_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Delete a strategy.
    
    Args:
        strategy_id: Strategy UUID
        current_user: Current authenticated user
        db: Database session
        
    Raises:
        HTTPException: 404 if strategy not found
    """
    strategy = db.query(Strategy).filter(
        Strategy.id == strategy_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not strategy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Strategy {strategy_id} not found"
        )
    
    try:
        db.delete(strategy)
        db.commit()
        
        logger.info(f"Deleted strategy {strategy_id} for user {current_user.id}")
        
    except Exception as e:
        db.rollback()
        logger.error(f"Unexpected error deleting strategy: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while deleting strategy"
        )
