"""
Training pipeline for ML models.
"""
import logging
import os
import random
import uuid
from datetime import datetime
from typing import Dict, Tuple, Optional

import boto3
import numpy as np
import pandas as pd
import torch
from botocore.exceptions import ClientError
from sqlalchemy.orm import Session

from app.config import settings
from app.models.model import Model
from app.services.data_service import DataService
from ml.features.engineering import create_features, create_rolling_windows
from ml.models.tcn import TCN
from ml.training.datasets import OHLCVDataset, normalize_windows
from ml.training.trainer import ModelTrainer

logger = logging.getLogger(__name__)


def set_seed(seed: int = 42):
    """
    Set random seeds for reproducibility.
    
    Args:
        seed: Random seed value (default: 42)
    """
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    logger.info(f"Random seed set to: {seed}")


class TrainingPipeline:
    """
    Pipeline for training ML models with full workflow orchestration.
    """
    
    def __init__(self, strategy_config: Dict, train_config: Dict):
        """
        Initialize training pipeline.
        
        Args:
            strategy_config: Strategy configuration (from StrategyConfig schema)
            train_config: Training configuration (epochs, batch_size, learning_rate, etc.)
        """
        self.strategy_config = strategy_config
        self.train_config = train_config
        self.scaler = None
        self.model = None
        self.trainer = None
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # Set seed for reproducibility
        seed = train_config.get('seed', 42)
        set_seed(seed)
        
        logger.info(f"TrainingPipeline initialized")
        logger.info(f"Strategy: {strategy_config.get('name', 'unknown')}")
        logger.info(f"Training config: {train_config}")
        logger.info(f"Device: {self.device}")
    
    def load_data(self, db: Session, start_date: str, end_date: str) -> pd.DataFrame:
        """
        Load OHLCV data from database.
        
        Args:
            db: Database session
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            
        Returns:
            DataFrame with OHLCV data
        """
        logger.info(f"Loading OHLCV data from {start_date} to {end_date}")
        
        symbols = self.strategy_config.get('symbols', [])
        timeframe = self.strategy_config.get('timeframe', '1d')
        
        all_data = []
        for symbol in symbols:
            logger.info(f"Loading data for symbol: {symbol}")
            data = DataService.get_ohlcv(
                db=db,
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                interval=timeframe
            )
            
            if data:
                symbol_df = pd.DataFrame(data)
                symbol_df['symbol'] = symbol
                all_data.append(symbol_df)
            else:
                logger.warning(f"No data found for symbol {symbol}")
        
        if not all_data:
            raise ValueError("No OHLCV data found for any symbol")
        
        # Combine all symbols
        ohlcv_df = pd.concat(all_data, ignore_index=True)
        
        # Sort by timestamp
        ohlcv_df = ohlcv_df.sort_values(['symbol', 'timestamp']).reset_index(drop=True)
        
        logger.info(f"Loaded {len(ohlcv_df)} rows of OHLCV data")
        logger.info(f"Date range: {ohlcv_df['timestamp'].min()} to {ohlcv_df['timestamp'].max()}")
        
        return ohlcv_df
    
    def engineer_features(self, ohlcv_df: pd.DataFrame) -> pd.DataFrame:
        """
        Engineer features from OHLCV data.
        
        Args:
            ohlcv_df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with engineered features
        """
        logger.info("Engineering features from OHLCV data")
        
        # Group by symbol and create features for each
        feature_dfs = []
        
        for symbol, group in ohlcv_df.groupby('symbol'):
            logger.info(f"Creating features for symbol: {symbol}")
            features_df = create_features(group, self.strategy_config)
            features_df['symbol'] = symbol
            feature_dfs.append(features_df)
        
        # Combine features
        features_df = pd.concat(feature_dfs, ignore_index=True)
        features_df = features_df.sort_values(['symbol', 'timestamp']).reset_index(drop=True)
        
        logger.info(f"Created features for {len(features_df)} rows")
        logger.info(f"Feature columns: {features_df.columns.tolist()}")
        
        return features_df
    
    def create_windows(self, features_df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        Create rolling windows from features.
        
        Args:
            features_df: DataFrame with engineered features
            
        Returns:
            Tuple of (windows_array, targets_array)
        """
        logger.info("Creating rolling windows")
        
        lookback_window = self.strategy_config.get('lookback_window', 64)
        
        # Create windows for each symbol separately, then combine
        all_windows = []
        all_targets = []
        
        for symbol, group in features_df.groupby('symbol'):
            logger.info(f"Creating windows for symbol: {symbol} ({len(group)} rows)")
            
            try:
                windows, targets = create_rolling_windows(group, window=lookback_window)
                all_windows.append(windows)
                all_targets.append(targets)
                logger.info(f"Created {len(windows)} windows for {symbol}")
            except Exception as e:
                logger.error(f"Error creating windows for {symbol}: {e}")
                continue
        
        if not all_windows:
            raise ValueError("No windows created for any symbol")
        
        # Combine all windows
        windows_array = np.concatenate(all_windows, axis=0)
        targets_array = np.concatenate(all_targets, axis=0)
        
        logger.info(f"Total windows created: {len(windows_array)}")
        logger.info(f"Window shape: {windows_array.shape}")
        logger.info(f"Targets shape: {targets_array.shape}")
        
        return windows_array, targets_array
    
    def _get_s3_client(self):
        """Get S3 client (MinIO or AWS S3)."""
        s3_client = boto3.client(
            's3',
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            use_ssl=False if settings.s3_endpoint.startswith('http://') else True
        )
        return s3_client
    
    def _upload_to_s3(self, file_path: str, s3_key: str) -> str:
        """
        Upload file to S3/MinIO.
        
        Args:
            file_path: Local file path
            s3_key: S3 object key (path in bucket)
            
        Returns:
            S3 key of uploaded file
        """
        logger.info(f"Uploading {file_path} to S3: {s3_key}")
        
        s3_client = self._get_s3_client()
        
        try:
            s3_client.upload_file(
                file_path,
                settings.s3_bucket_name,
                s3_key
            )
            logger.info(f"Successfully uploaded to S3: {s3_key}")
            return s3_key
        except ClientError as e:
            logger.error(f"Error uploading to S3: {e}")
            raise
    
    def _save_model_to_s3(self, model: TCN, scaler, metadata: Dict) -> str:
        """
        Save model, scaler, and metadata to S3.
        
        Args:
            model: Trained TCN model
            scaler: Fitted StandardScaler
            metadata: Model metadata
            
        Returns:
            S3 key of the saved model
        """
        logger.info("Saving model to S3")
        
        # Create unique model artifact path
        model_id = str(uuid.uuid4())
        artifact_dir = f"models/{model_id}"
        
        # Save model checkpoint to temporary file
        import tempfile
        with tempfile.TemporaryDirectory() as temp_dir:
            model_path = os.path.join(temp_dir, "model.pt")
            self.trainer.save_checkpoint(
                model_path,
                epoch=metadata.get('epochs_trained', 0),
                val_loss=metadata.get('best_val_loss', 0.0),
                scaler=scaler,
                additional_info=metadata
            )
            
            # Upload model
            s3_model_key = f"{artifact_dir}/model.pt"
            self._upload_to_s3(model_path, s3_model_key)
        
        logger.info(f"Model saved to S3: {s3_model_key}")
        return s3_model_key
    
    def run(
        self,
        db: Session,
        strategy_id: str,
        train_start_date: str,
        train_end_date: str,
        val_end_date: Optional[str] = None
    ) -> str:
        """
        Run the complete training pipeline.
        
        Args:
            db: Database session
            strategy_id: Strategy UUID
            train_start_date: Training data start date (YYYY-MM-DD)
            train_end_date: Training data end date (YYYY-MM-DD)
            val_end_date: Validation data end date (YYYY-MM-DD). If None, uses train_end_date
            
        Returns:
            Model UUID
        """
        if val_end_date is None:
            val_end_date = train_end_date
        
        logger.info("=" * 80)
        logger.info("Starting Training Pipeline")
        logger.info("=" * 80)
        
        try:
            # Step 1: Load data with strict date splits
            logger.info("\n[Step 1/9] Loading OHLCV data from database")
            ohlcv_df = self.load_data(db, train_start_date, val_end_date)
            
            # Split into train and validation by date
            split_date = pd.to_datetime(train_end_date)
            train_df = ohlcv_df[ohlcv_df['timestamp'] <= split_date].copy()
            val_df = ohlcv_df[ohlcv_df['timestamp'] > split_date].copy()
            
            logger.info(f"Training data: {len(train_df)} rows ({train_df['timestamp'].min()} to {train_df['timestamp'].max()})")
            logger.info(f"Validation data: {len(val_df)} rows ({val_df['timestamp'].min() if len(val_df) > 0 else 'N/A'} to {val_df['timestamp'].max() if len(val_df) > 0 else 'N/A'})")
            
            if len(train_df) == 0:
                raise ValueError("No training data found")
            if len(val_df) == 0:
                logger.warning("No validation data found - using last 20% of training data for validation")
                split_idx = int(len(train_df) * 0.8)
                val_df = train_df[split_idx:].copy()
                train_df = train_df[:split_idx].copy()
            
            # Step 2: Engineer features
            logger.info("\n[Step 2/9] Engineering features")
            train_features = self.engineer_features(train_df)
            val_features = self.engineer_features(val_df)
            
            # Step 3: Create windows
            logger.info("\n[Step 3/9] Creating rolling windows")
            train_windows, train_targets = self.create_windows(train_features)
            val_windows, val_targets = self.create_windows(val_features)
            
            logger.info(f"Training windows: {train_windows.shape}, Validation windows: {val_windows.shape}")
            
            # Step 4: Normalize (fit on train only!)
            logger.info("\n[Step 4/9] Normalizing features (fitting on training data only)")
            train_windows_normalized, scaler = normalize_windows(train_windows, fit=True)
            val_windows_normalized, _ = normalize_windows(val_windows, scaler=scaler, fit=False)
            self.scaler = scaler
            
            logger.info("Normalization completed (fitted on training, applied to validation)")
            
            # Step 5: Create dataloaders
            logger.info("\n[Step 5/9] Creating DataLoaders")
            batch_size = self.train_config.get('batch_size', 32)
            
            # Create separate datasets and dataloaders for train and val
            train_dataset = OHLCVDataset(train_windows_normalized, train_targets)
            val_dataset = OHLCVDataset(val_windows_normalized, val_targets)
            
            from torch.utils.data import DataLoader
            train_loader = DataLoader(
                train_dataset,
                batch_size=batch_size,
                shuffle=True,
                num_workers=0,
                pin_memory=True if torch.cuda.is_available() else False
            )
            val_loader = DataLoader(
                val_dataset,
                batch_size=batch_size,
                shuffle=False,
                num_workers=0,
                pin_memory=True if torch.cuda.is_available() else False
            )
            
            logger.info(f"DataLoaders created: batch_size={batch_size}")
            
            # Step 6: Initialize TCN model
            logger.info("\n[Step 6/9] Initializing TCN model")
            model_config = self.strategy_config.get('model_config', {})
            
            num_inputs = train_windows_normalized.shape[2]  # Number of features
            num_outputs = self.train_config.get('num_outputs', 2)
            hidden_channels = model_config.get('hidden_channels', [32, 64, 128])
            kernel_size = model_config.get('kernel_size', 3)
            dropout = model_config.get('dropout', 0.2)
            
            self.model = TCN(
                num_inputs=num_inputs,
                num_outputs=num_outputs,
                hidden_channels=hidden_channels,
                kernel_size=kernel_size,
                dropout=dropout
            )
            
            logger.info(f"Model initialized: {num_inputs} inputs, {num_outputs} outputs")
            logger.info(f"Hidden channels: {hidden_channels}, Kernel size: {kernel_size}, Dropout: {dropout}")
            
            # Step 7: Train model
            logger.info("\n[Step 7/9] Training model")
            learning_rate = self.train_config.get('learning_rate', 0.001)
            epochs = self.train_config.get('epochs', 100)
            early_stopping_patience = self.train_config.get('early_stopping_patience', 10)
            
            self.trainer = ModelTrainer(
                model=self.model,
                device=self.device,
                learning_rate=learning_rate
            )
            
            history = self.trainer.fit(
                train_loader=train_loader,
                val_loader=val_loader,
                epochs=epochs,
                early_stopping_patience=early_stopping_patience,
                save_best=False  # We'll save manually to S3
            )
            
            logger.info("Training completed")
            logger.info(f"Best validation loss: {self.trainer.best_val_loss:.6f} at epoch {self.trainer.best_epoch}")
            
            # Step 8: Save model and metadata to S3
            logger.info("\n[Step 8/9] Saving model to S3/MinIO")
            
            metadata = {
                'strategy_config': self.strategy_config,
                'train_config': self.train_config,
                'model_config': {
                    'num_inputs': num_inputs,
                    'num_outputs': num_outputs,
                    'hidden_channels': hidden_channels,
                    'kernel_size': kernel_size,
                    'dropout': dropout,
                    'architecture': 'tcn'
                },
                'training_history': {
                    'train_loss': history['train_loss'],
                    'val_loss': history['val_loss'],
                    'epoch': history['epoch']
                },
                'best_val_loss': float(self.trainer.best_val_loss),
                'best_epoch': self.trainer.best_epoch,
                'epochs_trained': len(history['epoch']),
                'train_start_date': train_start_date,
                'train_end_date': train_end_date,
                'val_end_date': val_end_date,
                'num_train_samples': len(train_windows),
                'num_val_samples': len(val_windows),
                'created_at': datetime.utcnow().isoformat()
            }
            
            artifact_path = self._save_model_to_s3(self.model, self.scaler, metadata)
            
            # Step 9: Update database with model record
            logger.info("\n[Step 9/9] Creating database record")
            
            # Get next version for this strategy
            strategy_uuid = uuid.UUID(strategy_id)
            latest_model = db.query(Model).filter(
                Model.strategy_id == strategy_uuid
            ).order_by(Model.version.desc()).first()
            
            next_version = (latest_model.version + 1) if latest_model else 1
            
            # Create model record
            db_model = Model(
                strategy_id=strategy_uuid,
                version=next_version,
                architecture=model_config.get('architecture', 'tcn'),
                hyperparameters={
                    'hidden_channels': hidden_channels,
                    'kernel_size': kernel_size,
                    'dropout': dropout,
                    'num_inputs': num_inputs,
                    'num_outputs': num_outputs
                },
                training_config={
                    'batch_size': batch_size,
                    'learning_rate': learning_rate,
                    'epochs': epochs,
                    'early_stopping_patience': early_stopping_patience,
                    'seed': self.train_config.get('seed', 42)
                },
                train_start_date=pd.to_datetime(train_start_date),
                train_end_date=pd.to_datetime(train_end_date),
                val_metrics={
                    'best_val_loss': float(self.trainer.best_val_loss),
                    'best_epoch': self.trainer.best_epoch,
                    'final_train_loss': float(history['train_loss'][-1]) if history['train_loss'] else None,
                    'final_val_loss': float(history['val_loss'][-1]) if history['val_loss'] else None
                },
                artifact_path=artifact_path,
                status='completed',
                trained_at=datetime.utcnow()
            )
            
            db.add(db_model)
            db.commit()
            db.refresh(db_model)
            
            model_id = str(db_model.id)
            
            logger.info("=" * 80)
            logger.info(f"Training Pipeline Completed Successfully")
            logger.info(f"Model ID: {model_id}")
            logger.info(f"Model Version: {next_version}")
            logger.info(f"Artifact Path: {artifact_path}")
            logger.info("=" * 80)
            
            return model_id
            
        except Exception as e:
            logger.error(f"Training pipeline failed: {e}", exc_info=True)
            raise
