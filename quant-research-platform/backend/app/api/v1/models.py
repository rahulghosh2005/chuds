"""
API endpoints for model management and training.
"""
import logging
from typing import List, Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.model import Model
from app.models.strategy import Strategy
from app.models.user import User
from app.auth.routes import get_current_user
from workers.training_tasks import train_model

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/models", tags=["models"])


@router.post("/train", status_code=status.HTTP_202_ACCEPTED)
async def train_model(
    strategy_id: UUID = Body(..., description="Strategy ID to train model for"),
    train_start_date: str = Body(..., description="Training start date (YYYY-MM-DD)"),
    train_end_date: str = Body(..., description="Training end date (YYYY-MM-DD)"),
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Trigger model training for a strategy.
    
    Args:
        strategy_id: Strategy UUID
        train_start_date: Training period start date
        train_end_date: Training period end date
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Task ID and status
        
    Raises:
        HTTPException: 404 if strategy not found, 400 if validation fails
    """
    # Verify strategy exists and belongs to user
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
        # Build default train_config based on strategy
        train_config = strategy.config.get('model_config', {}).get('training_config', {
            'batch_size': 32,
            'learning_rate': 0.001,
            'epochs': 100,
            'early_stopping_patience': 10,
            'seed': 42
        })
        
        # Trigger Celery task
        task = train_model.delay(
            strategy_id=str(strategy_id),
            train_config=train_config,
            train_start_date=train_start_date,
            train_end_date=train_end_date
        )
        
        logger.info(f"Triggered training task {task.id} for strategy {strategy_id}")
        
        return {
            "task_id": task.id,
            "status": "queued",
            "strategy_id": strategy_id
        }
        
    except Exception as e:
        logger.error(f"Failed to trigger training task: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger training task: {str(e)}"
        )


@router.get("/", response_model=List[dict])
async def list_models(
    strategy_id: Optional[UUID] = None,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """
    List models, optionally filtered by strategy.
    
    Args:
        strategy_id: Optional strategy ID to filter by
        current_user: Current authenticated user
        db: Database session
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        List of models
    """
    query = db.query(Model).join(Strategy).filter(Strategy.user_id == current_user.id)
    
    if strategy_id:
        query = query.filter(Model.strategy_id == strategy_id)
    
    models = query.order_by(desc(Model.created_at)).offset(skip).limit(limit).all()
    
    # Convert to dict format with all fields
    result = []
    for model in models:
        result.append({
            "id": model.id,
            "strategy_id": model.strategy_id,
            "version": model.version,
            "architecture": model.architecture,
            "hyperparameters": model.hyperparameters,
            "training_config": model.training_config,
            "train_start_date": model.train_start_date,
            "train_end_date": model.train_end_date,
            "val_metrics": model.val_metrics,
            "artifact_path": model.artifact_path,
            "status": model.status,
            "trained_at": model.trained_at,
            "created_at": model.created_at
        })
    
    return result


@router.get("/{model_id}", response_model=dict)
async def get_model(
    model_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Get a specific model by ID.
    
    Args:
        model_id: Model UUID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Model details
        
    Raises:
        HTTPException: 404 if model not found or not accessible
    """
    model = db.query(Model).join(Strategy).filter(
        Model.id == model_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found"
        )
    
    return {
        "id": model.id,
        "strategy_id": model.strategy_id,
        "version": model.version,
        "architecture": model.architecture,
        "hyperparameters": model.hyperparameters,
        "training_config": model.training_config,
        "train_start_date": model.train_start_date,
        "train_end_date": model.train_end_date,
        "val_metrics": model.val_metrics,
        "artifact_path": model.artifact_path,
        "status": model.status,
        "trained_at": model.trained_at,
        "created_at": model.created_at
    }


@router.get("/{model_id}/metrics", response_model=dict)
async def get_model_metrics(
    model_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Get validation metrics for a model.
    
    Args:
        model_id: Model UUID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Model validation metrics
        
    Raises:
        HTTPException: 404 if model not found
    """
    model = db.query(Model).join(Strategy).filter(
        Model.id == model_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found"
        )
    
    return {
        "model_id": model.id,
        "val_metrics": model.val_metrics,
        "status": model.status,
        "trained_at": model.trained_at
    }


@router.post("/{model_id}/predict", response_model=dict)
async def predict(
    model_id: UUID,
    features: dict = Body(..., description="Feature array for prediction"),
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Get prediction from a trained model.
    
    Args:
        model_id: Model UUID
        features: Feature data for prediction (window shape: [batch, seq_len, features])
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Prediction result
        
    Raises:
        HTTPException: 404 if model not found, 400 if model not trained, 500 on prediction error
    """
    model_record = db.query(Model).join(Strategy).filter(
        Model.id == model_id,
        Strategy.user_id == current_user.id
    ).first()
    
    if not model_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found"
        )
    
    if model_record.status != "trained":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Model {model_id} is not trained (status: {model_record.status})"
        )
    
    try:
        # TODO: Implement actual model loading and prediction
        # This is a placeholder - actual implementation would:
        # 1. Load model from S3/MinIO using artifact_path
        # 2. Load scaler
        # 3. Preprocess features
        # 4. Run inference
        # 5. Return prediction
        
        logger.warning(f"Prediction endpoint not fully implemented for model {model_id}")
        
        return {
            "model_id": model_id,
            "prediction": None,
            "message": "Prediction endpoint not yet implemented"
        }
        
    except Exception as e:
        logger.error(f"Prediction failed for model {model_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}"
        )
