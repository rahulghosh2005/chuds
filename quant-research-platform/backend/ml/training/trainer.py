"""
Model trainer for training PyTorch models with early stopping and checkpointing.
"""
import os
import logging
from typing import Dict, Optional, Tuple
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from tqdm import tqdm

logger = logging.getLogger(__name__)


class ModelTrainer:
    """
    Trainer class for training PyTorch models with early stopping and checkpointing.
    """
    
    def __init__(
        self,
        model: nn.Module,
        device: torch.device,
        learning_rate: float = 0.001,
        weight_decay: float = 0.0
    ):
        """
        Initialize trainer.
        
        Args:
            model: PyTorch model to train
            device: Device to train on (cuda or cpu)
            learning_rate: Learning rate for optimizer (default: 0.001)
            weight_decay: L2 regularization weight (default: 0.0)
        """
        self.model = model.to(device)
        self.device = device
        self.learning_rate = learning_rate
        
        # Setup optimizer (Adam)
        self.optimizer = torch.optim.Adam(
            self.model.parameters(),
            lr=learning_rate,
            weight_decay=weight_decay
        )
        
        # Loss function: MSE for distribution/regression output
        self.criterion = nn.MSELoss()
        
        # Training history
        self.history = {
            'train_loss': [],
            'val_loss': [],
            'epoch': []
        }
        
        # Best model tracking
        self.best_val_loss = float('inf')
        self.best_model_state = None
        self.best_epoch = 0
        
        logger.info(f"ModelTrainer initialized on device: {device}")
        logger.info(f"Learning rate: {learning_rate}, Weight decay: {weight_decay}")
    
    def train_epoch(self, train_loader: DataLoader) -> float:
        """
        Train the model for one epoch.
        
        Args:
            train_loader: DataLoader for training data
            
        Returns:
            Average training loss for the epoch
        """
        self.model.train()
        total_loss = 0.0
        num_batches = 0
        
        # Progress bar for training
        pbar = tqdm(train_loader, desc="Training", leave=False)
        
        for batch_idx, (windows, targets) in enumerate(pbar):
            # Move data to device
            windows = windows.to(self.device)  # [batch, seq_len, features]
            targets = targets.to(self.device)  # [batch, 1]
            
            # Zero gradients
            self.optimizer.zero_grad()
            
            # Forward pass
            predictions = self.model(windows)  # [batch, num_outputs]
            
            # Calculate loss
            # If model outputs distribution (2 outputs), we might need to handle differently
            # For now, assume regression: squeeze targets if needed
            if targets.dim() > 1 and targets.size(1) == 1:
                targets = targets.squeeze(1)
            
            # Handle case where predictions might be [batch, 2] (distribution)
            # and targets are [batch] (single value)
            if predictions.size(1) == 2 and targets.dim() == 1:
                # For distribution output, use first column or both
                # Assuming first column is mean prediction for MSE
                predictions = predictions[:, 0]
            
            loss = self.criterion(predictions, targets)
            
            # Backward pass
            loss.backward()
            
            # Gradient clipping to prevent exploding gradients
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            
            # Update weights
            self.optimizer.step()
            
            # Accumulate loss
            total_loss += loss.item()
            num_batches += 1
            
            # Update progress bar
            pbar.set_postfix({'loss': f'{loss.item():.6f}'})
        
        avg_loss = total_loss / num_batches if num_batches > 0 else 0.0
        return avg_loss
    
    def validate(self, val_loader: DataLoader) -> float:
        """
        Validate the model on validation data.
        
        Args:
            val_loader: DataLoader for validation data
            
        Returns:
            Average validation loss
        """
        self.model.eval()
        total_loss = 0.0
        num_batches = 0
        
        # Progress bar for validation
        pbar = tqdm(val_loader, desc="Validation", leave=False)
        
        with torch.no_grad():
            for windows, targets in pbar:
                # Move data to device
                windows = windows.to(self.device)
                targets = targets.to(self.device)
                
                # Forward pass
                predictions = self.model(windows)
                
                # Handle targets and predictions shape
                if targets.dim() > 1 and targets.size(1) == 1:
                    targets = targets.squeeze(1)
                
                if predictions.size(1) == 2 and targets.dim() == 1:
                    predictions = predictions[:, 0]
                
                # Calculate loss
                loss = self.criterion(predictions, targets)
                
                # Accumulate loss
                total_loss += loss.item()
                num_batches += 1
                
                # Update progress bar
                pbar.set_postfix({'loss': f'{loss.item():.6f}'})
        
        avg_loss = total_loss / num_batches if num_batches > 0 else 0.0
        return avg_loss
    
    def fit(
        self,
        train_loader: DataLoader,
        val_loader: DataLoader,
        epochs: int = 100,
        early_stopping_patience: int = 10,
        save_best: bool = True,
        checkpoint_dir: Optional[str] = None
    ) -> Dict[str, list]:
        """
        Train the model with early stopping.
        
        Args:
            train_loader: DataLoader for training data
            val_loader: DataLoader for validation data
            epochs: Maximum number of epochs (default: 100)
            early_stopping_patience: Number of epochs to wait before stopping (default: 10)
            save_best: Whether to save best model checkpoints (default: True)
            checkpoint_dir: Directory to save checkpoints (default: None)
            
        Returns:
            Dictionary containing training history (train_loss, val_loss, epoch)
        """
        if checkpoint_dir and save_best:
            os.makedirs(checkpoint_dir, exist_ok=True)
        
        # Reset history
        self.history = {
            'train_loss': [],
            'val_loss': [],
            'epoch': []
        }
        
        self.best_val_loss = float('inf')
        self.best_model_state = None
        self.best_epoch = 0
        
        patience_counter = 0
        
        logger.info(f"Starting training for {epochs} epochs")
        logger.info(f"Early stopping patience: {early_stopping_patience}")
        
        # Main training loop
        for epoch in range(epochs):
            logger.info(f"\nEpoch {epoch + 1}/{epochs}")
            
            # Train
            train_loss = self.train_epoch(train_loader)
            
            # Validate
            val_loss = self.validate(val_loader)
            
            # Update history
            self.history['train_loss'].append(train_loss)
            self.history['val_loss'].append(val_loss)
            self.history['epoch'].append(epoch + 1)
            
            # Check for improvement
            is_best = val_loss < self.best_val_loss
            if is_best:
                self.best_val_loss = val_loss
                self.best_epoch = epoch + 1
                self.best_model_state = self.model.state_dict().copy()
                patience_counter = 0
                logger.info(f"✓ New best validation loss: {val_loss:.6f} (epoch {epoch + 1})")
                
                # Save checkpoint if enabled
                if save_best and checkpoint_dir:
                    checkpoint_path = os.path.join(checkpoint_dir, 'best_model.pt')
                    self.save_checkpoint(checkpoint_path, epoch + 1, val_loss)
            else:
                patience_counter += 1
                logger.info(f"Validation loss: {val_loss:.6f} (no improvement, patience: {patience_counter}/{early_stopping_patience})")
            
            # Early stopping
            if patience_counter >= early_stopping_patience:
                logger.info(f"\nEarly stopping triggered after {epoch + 1} epochs")
                logger.info(f"Best validation loss: {self.best_val_loss:.6f} at epoch {self.best_epoch}")
                break
            
            # Log progress
            logger.info(f"Train Loss: {train_loss:.6f}, Val Loss: {val_loss:.6f}")
        
        # Restore best model
        if self.best_model_state is not None:
            self.model.load_state_dict(self.best_model_state)
            logger.info(f"\nTraining completed. Restored best model from epoch {self.best_epoch}")
            logger.info(f"Best validation loss: {self.best_val_loss:.6f}")
        else:
            logger.warning("No best model state found, using final model")
        
        return self.history
    
    def save_checkpoint(
        self,
        path: str,
        epoch: int,
        val_loss: float,
        scaler: Optional[object] = None,
        additional_info: Optional[Dict] = None
    ):
        """
        Save model checkpoint.
        
        Args:
            path: Path to save checkpoint
            epoch: Current epoch number
            val_loss: Current validation loss
            scaler: Optional scaler object (StandardScaler) to save
            additional_info: Optional dictionary with additional info to save
        """
        checkpoint = {
            'epoch': epoch,
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'val_loss': val_loss,
            'best_val_loss': self.best_val_loss,
            'learning_rate': self.learning_rate,
            'model_config': {
                'num_inputs': getattr(self.model, 'num_inputs', None),
                'num_outputs': getattr(self.model, 'num_outputs', None),
                'hidden_channels': getattr(self.model, 'hidden_channels', None),
                'kernel_size': getattr(self.model, 'kernel_size', None),
            }
        }
        
        # Save scaler if provided
        if scaler is not None:
            import pickle
            import io
            scaler_bytes = io.BytesIO()
            pickle.dump(scaler, scaler_bytes)
            checkpoint['scaler'] = scaler_bytes.getvalue()
        
        # Add additional info if provided
        if additional_info:
            checkpoint['additional_info'] = additional_info
        
        # Save checkpoint
        torch.save(checkpoint, path)
        logger.info(f"Checkpoint saved to {path}")
    
    def load_checkpoint(self, path: str, load_optimizer: bool = True) -> Dict:
        """
        Load model checkpoint.
        
        Args:
            path: Path to checkpoint file
            load_optimizer: Whether to load optimizer state (default: True)
            
        Returns:
            Dictionary containing checkpoint information
        """
        checkpoint = torch.load(path, map_location=self.device)
        
        # Load model state
        self.model.load_state_dict(checkpoint['model_state_dict'])
        
        # Load optimizer state if requested
        if load_optimizer and 'optimizer_state_dict' in checkpoint:
            self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        
        # Restore best values
        self.best_val_loss = checkpoint.get('best_val_loss', checkpoint.get('val_loss', float('inf')))
        self.best_epoch = checkpoint.get('epoch', 0)
        
        logger.info(f"Checkpoint loaded from {path}")
        logger.info(f"Epoch: {checkpoint.get('epoch', 'unknown')}, Val Loss: {checkpoint.get('val_loss', 'unknown')}")
        
        return checkpoint
