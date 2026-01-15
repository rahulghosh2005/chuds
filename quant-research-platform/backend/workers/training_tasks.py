"""
Celery tasks for model training.
"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import uuid

from sqlalchemy.orm import Session
from celery import Task
import torch

from workers.celery_app import celery_app
from app.database import SessionLocal
from app.models.strategy import Strategy
from app.models.model import Model
from ml.training.pipeline import TrainingPipeline, set_seed

logger = logging.getLogger(__name__)


class TrainingTask(Task):
    """Custom task class for training with database session management."""
    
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
    base=TrainingTask,
    name='training.train_model',
    max_retries=1,  # Training is expensive, only retry once
    default_retry_delay=300  # Retry after 5 minutes
)
def train_model(
    self,
    strategy_id: str,
    train_config: Dict[str, Any],
    train_start_date: str,
    train_end_date: str,
    val_end_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Train a model for a given strategy.
    
    Args:
        self: Task instance (bound task)
        strategy_id: Strategy UUID string
        train_config: Training configuration dictionary
        train_start_date: Training data start date (YYYY-MM-DD)
        train_end_date: Training data end date (YYYY-MM-DD)
        val_end_date: Validation data end date (YYYY-MM-DD, optional)
        
    Returns:
        Dictionary with training results (model_id, status, metrics)
        
    Raises:
        Exception: If training fails
    """
    task_id = self.request.id
    db = self.db
    
    try:
        logger.info(f"[Task {task_id}] Starting model training for strategy {strategy_id}")
        
        # Update task state to PROGRESS
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': 100,
                'status': 'Initializing training pipeline...'
            }
        )
        
        # Step 1: Load strategy from database
        logger.info(f"[Task {task_id}] Loading strategy from database")
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 5,
                'total': 100,
                'status': 'Loading strategy configuration...'
            }
        )
        
        strategy = db.query(Strategy).filter(Strategy.id == uuid.UUID(strategy_id)).first()
        if not strategy:
            raise ValueError(f"Strategy {strategy_id} not found")
        
        strategy_config = strategy.config
        
        # Get model version for this strategy
        latest_model = db.query(Model).filter(
            Model.strategy_id == uuid.UUID(strategy_id)
        ).order_by(Model.version.desc()).first()
        
        next_version = (latest_model.version + 1) if latest_model else 1
        
        # Create initial model record with 'training' status
        logger.info(f"[Task {task_id}] Creating model record in database")
        db_model = Model(
            strategy_id=uuid.UUID(strategy_id),
            version=next_version,
            architecture=strategy_config.get('model_config', {}).get('architecture', 'tcn'),
            hyperparameters=strategy_config.get('model_config', {}),
            training_config=train_config,
            train_start_date=datetime.strptime(train_start_date, '%Y-%m-%d'),
            train_end_date=datetime.strptime(train_end_date, '%Y-%m-%d'),
            artifact_path='',  # Will be updated after training
            status='training'
        )
        db.add(db_model)
        db.commit()
        db.refresh(db_model)
        
        model_id = str(db_model.id)
        logger.info(f"[Task {task_id}] Created model record: {model_id} (version {next_version})")
        
        # Step 2: Set seed for reproducibility
        logger.info(f"[Task {task_id}] Setting random seed")
        seed = train_config.get('seed', 42)
        set_seed(seed)
        
        # Step 3: Detect device (GPU/CPU)
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        logger.info(f"[Task {task_id}] Using device: {device}")
        if torch.cuda.is_available():
            logger.info(f"[Task {task_id}] GPU: {torch.cuda.get_device_name(0)}")
            logger.info(f"[Task {task_id}] CUDA Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
        
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 10,
                'total': 100,
                'status': f'Initialized pipeline (device: {device})...'
            }
        )
        
        # Step 4: Initialize and run training pipeline
        logger.info(f"[Task {task_id}] Initializing TrainingPipeline")
        pipeline = TrainingPipeline(
            strategy_config=strategy_config,
            train_config=train_config
        )
        
        # Override device if needed
        pipeline.device = device
        
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 15,
                'total': 100,
                'status': 'Starting training pipeline...'
            }
        )
        
        # Run training pipeline
        logger.info(f"[Task {task_id}] Running training pipeline")
        result_model_id = pipeline.run(
            db=db,
            strategy_id=strategy_id,
            train_start_date=train_start_date,
            train_end_date=train_end_date,
            val_end_date=val_end_date
        )
        
        # Verify model ID matches
        if result_model_id != model_id:
            logger.warning(f"[Task {task_id}] Model ID mismatch: expected {model_id}, got {result_model_id}")
        
        # Reload model to get updated status and metrics
        db.refresh(db_model)
        
        logger.info(f"[Task {task_id}] Training completed successfully")
        logger.info(f"[Task {task_id}] Model ID: {model_id}, Best Val Loss: {db_model.val_metrics.get('best_val_loss', 'N/A') if db_model.val_metrics else 'N/A'}")
        
        # Final result
        result = {
            'model_id': model_id,
            'strategy_id': strategy_id,
            'version': next_version,
            'status': 'completed',
            'artifact_path': db_model.artifact_path,
            'val_metrics': db_model.val_metrics,
            'trained_at': db_model.trained_at.isoformat() if db_model.trained_at else None
        }
        
        self.update_state(
            state='SUCCESS',
            meta=result
        )
        
        return result
        
    except ValueError as e:
        # Validation error - don't retry
        error_msg = f"Validation error during training: {str(e)}"
        logger.error(f"[Task {task_id}] {error_msg}", exc_info=True)
        
        # Update model status to failed
        try:
            if 'db_model' in locals() and db_model:
                db_model.status = 'failed'
                db.commit()
        except Exception as db_error:
            logger.error(f"[Task {task_id}] Error updating model status: {db_error}")
            try:
                db.rollback()
            except Exception:
                pass
        
        self.update_state(
            state='FAILURE',
            meta={
                'model_id': model_id if 'model_id' in locals() else None,
                'strategy_id': strategy_id,
                'error': error_msg,
                'status': 'validation_error'
            }
        )
        raise
        
    except Exception as e:
        # Unexpected error - retry once
        error_msg = f"Training failed: {str(e)}"
        logger.error(f"[Task {task_id}] {error_msg}", exc_info=True)
        
        # Update model status to failed (or keep as training if will retry)
        retry_count = self.request.retries
        max_retries = self.max_retries
        
        try:
            if 'db_model' in locals() and db_model:
                if retry_count >= max_retries:
                    # Max retries reached, mark as failed
                    db_model.status = 'failed'
                # Otherwise leave as 'training' for retry
                db.commit()
        except Exception as db_error:
            logger.error(f"[Task {task_id}] Error updating model status: {db_error}")
            try:
                db.rollback()
            except Exception:
                pass
        
        retry_count = self.request.retries
        max_retries = self.max_retries
        
        self.update_state(
            state='RETRY' if retry_count < max_retries else 'FAILURE',
            meta={
                'model_id': model_id if 'model_id' in locals() else None,
                'strategy_id': strategy_id,
                'error': error_msg,
                'retry_count': retry_count,
                'max_retries': max_retries,
                'status': 'retrying' if retry_count < max_retries else 'failed'
            }
        )
        
        if retry_count < max_retries:
            # Retry the task
            raise self.retry(exc=e, countdown=300)  # Retry after 5 minutes
        else:
            # Max retries reached, fail permanently
            raise
