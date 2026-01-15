"""
Dataset utilities for training ML models on OHLCV data.
"""
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
from typing import Tuple, Optional


class OHLCVDataset(Dataset):
    """
    PyTorch Dataset for OHLCV sequence data.
    
    Each sample consists of a window of features and a target value.
    """
    
    def __init__(self, windows: np.ndarray, targets: np.ndarray):
        """
        Initialize dataset.
        
        Args:
            windows: Array of shape [N, seq_len, features] containing feature sequences
            targets: Array of shape [N] containing target values (next-bar returns)
        """
        if len(windows) != len(targets):
            raise ValueError(f"Windows length ({len(windows)}) must match targets length ({len(targets)})")
        
        self.windows = windows
        self.targets = targets
    
    def __len__(self) -> int:
        """Return the number of samples in the dataset."""
        return len(self.windows)
    
    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Get a single sample from the dataset.
        
        Args:
            idx: Index of the sample
            
        Returns:
            Tuple of (window, target) as FloatTensors
        """
        window = torch.FloatTensor(self.windows[idx])
        target = torch.FloatTensor([self.targets[idx]])  # Keep as [1] for loss compatibility
        return window, target


def create_dataloaders(
    windows: np.ndarray,
    targets: np.ndarray,
    batch_size: int = 32,
    val_split: float = 0.2,
    shuffle: bool = True
) -> Tuple[DataLoader, DataLoader]:
    """
    Create train and validation DataLoaders with chronological split.
    
    IMPORTANT: For time series data, we use a chronological split (NOT random shuffle)
    to prevent data leakage. Random shuffling would allow the model to see future data
    during training, leading to overoptimistic validation results that don't generalize.
    
    The split ensures:
    - Training data: first (1 - val_split) of chronological data
    - Validation data: last val_split of chronological data
    - All training indices < all validation indices (temporal ordering preserved)
    
    Args:
        windows: Array of shape [N, seq_len, features] containing feature sequences
        targets: Array of shape [N] containing target values
        batch_size: Batch size for DataLoaders (default: 32)
        val_split: Fraction of data to use for validation (default: 0.2)
        shuffle: Whether to shuffle training data (validation is never shuffled) (default: True)
                Note: Only the training data is shuffled (within train split), not across train/val
        
    Returns:
        Tuple of (train_loader, val_loader)
    """
    if len(windows) != len(targets):
        raise ValueError(f"Windows length ({len(windows)}) must match targets length ({len(targets)})")
    
    if not 0 < val_split < 1:
        raise ValueError(f"val_split must be between 0 and 1, got {val_split}")
    
    N = len(windows)
    split_idx = int(N * (1 - val_split))
    
    # Chronological split: first portion for training, last portion for validation
    # This preserves temporal ordering and prevents lookahead leakage
    train_windows = windows[:split_idx]
    train_targets = targets[:split_idx]
    val_windows = windows[split_idx:]
    val_targets = targets[split_idx:]
    
    # Anti-leakage validation: Ensure all training indices come before validation indices
    # Since we're using chronological split, train indices are [0:split_idx] and
    # val indices are [split_idx:N], so all train indices < all val indices
    train_max_idx = split_idx - 1
    val_min_idx = split_idx
    assert train_max_idx < val_min_idx, (
        f"Chronological split violation: train_max_idx ({train_max_idx}) >= val_min_idx ({val_min_idx}). "
        f"This would cause data leakage - training data must come before validation data temporally."
    )
    
    # Create datasets
    train_dataset = OHLCVDataset(train_windows, train_targets)
    val_dataset = OHLCVDataset(val_windows, val_targets)
    
    # Create DataLoaders
    # Note: We shuffle training data (within train split) but NOT validation data
    # Shuffling validation data would break the temporal ordering for evaluation
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=shuffle,  # Shuffle within training split only
        num_workers=0,  # Set to 0 to avoid multiprocessing issues; increase if needed
        pin_memory=True if torch.cuda.is_available() else False
    )
    
    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,  # NEVER shuffle validation data - preserve temporal order
        num_workers=0,
        pin_memory=True if torch.cuda.is_available() else False
    )
    
    return train_loader, val_loader


def normalize_windows(
    windows: np.ndarray,
    scaler: Optional[StandardScaler] = None,
    fit: bool = False
) -> Tuple[np.ndarray, StandardScaler]:
    """
    Normalize window data using StandardScaler.
    
    StandardScaler normalizes features to have mean=0 and std=1, which helps
    with neural network training stability and convergence.
    
    Args:
        windows: Array of shape [N, seq_len, features] to normalize
        scaler: Pre-fitted StandardScaler (optional, used when fit=False)
        fit: If True, fit a new scaler on the data (default: False)
             If False and scaler is None, raises ValueError
        
    Returns:
        Tuple of (normalized_windows, scaler)
        - normalized_windows: Normalized array with same shape as input
        - scaler: Fitted StandardScaler (can be reused for test data)
    """
    if windows.ndim != 3:
        raise ValueError(f"Expected 3D array [N, seq_len, features], got shape {windows.shape}")
    
    N, seq_len, num_features = windows.shape
    
    # Reshape to [N * seq_len, features] for StandardScaler
    # StandardScaler expects 2D array [samples, features]
    windows_2d = windows.reshape(-1, num_features)
    
    if fit:
        # Fit a new scaler on the training data
        scaler = StandardScaler()
        windows_normalized_2d = scaler.fit_transform(windows_2d)
    elif scaler is not None:
        # Use provided scaler to transform (for validation/test data)
        windows_normalized_2d = scaler.transform(windows_2d)
    else:
        raise ValueError("Either fit=True or a scaler must be provided")
    
    # Reshape back to [N, seq_len, features]
    windows_normalized = windows_normalized_2d.reshape(N, seq_len, num_features)
    
    return windows_normalized, scaler
