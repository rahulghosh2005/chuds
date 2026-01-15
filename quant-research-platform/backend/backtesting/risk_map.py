"""
Risk management policy for position sizing and signal generation.
"""
import logging
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)


class RiskMapPolicy:
    """
    Risk management policy that applies neutral zones, position scaling, and exposure limits.
    """
    
    def __init__(
        self,
        neutral_zone: tuple[float, float],
        position_scaler: str = "inverse_volatility",
        max_exposure: float = 1.0,
        max_turnover_per_day: Optional[float] = None,
        volatility_window: int = 20
    ):
        """
        Initialize risk map policy.
        
        Args:
            neutral_zone: Tuple (lower_bound, upper_bound) for deadband
            position_scaler: Scaling method ("inverse_volatility" or "fixed")
            max_exposure: Maximum position exposure (default: 1.0 = 100%)
            max_turnover_per_day: Maximum daily turnover (optional)
            volatility_window: Window for volatility calculation (default: 20)
        """
        self.neutral_zone = neutral_zone
        self.position_scaler = position_scaler
        self.max_exposure = max_exposure
        self.max_turnover_per_day = max_turnover_per_day
        self.volatility_window = volatility_window
        
        if neutral_zone[0] >= neutral_zone[1]:
            raise ValueError("Neutral zone lower bound must be < upper bound")
        
        logger.info(f"RiskMapPolicy initialized: neutral_zone={neutral_zone}, scaler={position_scaler}, max_exposure={max_exposure}")
    
    def apply(
        self,
        forecast: float,
        current_position: float,
        volatility: Optional[float] = None,
        price: Optional[float] = None
    ) -> float:
        """
        Apply risk map to convert forecast to target position signal.
        
        The risk map applies:
        1. Neutral zone deadband: signals in [-neutral_lower, neutral_upper] result in zero position
        2. Position scaling: inverse volatility or fixed scaling
        3. Max exposure cap: limit maximum position size
        
        Args:
            forecast: Model forecast (typically normalized return prediction)
            current_position: Current position size (can be negative for short)
            volatility: Current volatility (required for inverse_volatility scaling)
            price: Current price (optional, for normalization)
            
        Returns:
            Target position signal (-1.0 to 1.0, where 1.0 = max long, -1.0 = max short)
        """
        # Step 1: Apply neutral zone (deadband)
        # If forecast is within neutral zone, target position is 0
        lower_bound, upper_bound = self.neutral_zone
        
        if lower_bound <= forecast <= upper_bound:
            # Within neutral zone - target is zero (exit position)
            target_signal = 0.0
        elif forecast < lower_bound:
            # Below neutral zone - short signal (negative)
            # Map forecast from [lower_bound, -infinity) to [0, -1]
            # Use a simple linear mapping: assume forecast range is roughly [-2, 2]
            # Map lower_bound -> 0, and more negative -> -1
            # For simplicity, map (forecast - lower_bound) proportionally to [-1, 0]
            # We'll normalize assuming forecast can go to at least lower_bound - 1.0
            forecast_range = abs(lower_bound) + 1.0  # Assume forecast can be lower_bound - 1.0
            distance_below = lower_bound - forecast  # How far below the lower bound
            normalized = min(distance_below / forecast_range, 1.0)  # Normalize to [0, 1]
            target_signal = -normalized  # Map to [-1, 0]
        else:  # forecast > upper_bound
            # Above neutral zone - long signal (positive)
            # Map forecast from (upper_bound, infinity] to [0, 1]
            # Similar approach: map upper_bound -> 0, and more positive -> 1
            forecast_range = abs(upper_bound) + 1.0  # Assume forecast can be upper_bound + 1.0
            distance_above = forecast - upper_bound  # How far above the upper bound
            normalized = min(distance_above / forecast_range, 1.0)  # Normalize to [0, 1]
            target_signal = normalized  # Map to [0, 1]
        
        # Ensure signal is in valid range
        target_signal = np.clip(target_signal, -1.0, 1.0)
        
        # Step 2: Apply position scaling
        if self.position_scaler == "inverse_volatility":
            if volatility is None or volatility <= 0:
                logger.warning("Volatility not provided or invalid, using fixed scaling")
                scale_factor = 1.0
            else:
                # Inverse volatility scaling: lower volatility = larger position
                # Normalize by typical volatility (e.g., 0.02 = 2% daily vol)
                # scale_factor = base_volatility / current_volatility
                base_volatility = 0.02  # 2% daily volatility baseline
                scale_factor = min(base_volatility / volatility, 2.0)  # Cap scaling at 2x
                target_signal *= scale_factor
        elif self.position_scaler == "fixed":
            # No scaling, use as-is
            pass
        else:
            raise ValueError(f"Unknown position scaler: {self.position_scaler}")
        
        # Step 3: Apply max exposure cap
        target_signal = np.clip(target_signal, -self.max_exposure, self.max_exposure)
        
        # Step 4: Apply max turnover constraint (if specified)
        if self.max_turnover_per_day is not None:
            position_change = abs(target_signal - current_position)
            if position_change > self.max_turnover_per_day:
                # Limit position change to max turnover
                if target_signal > current_position:
                    target_signal = current_position + self.max_turnover_per_day
                else:
                    target_signal = current_position - self.max_turnover_per_day
                target_signal = np.clip(target_signal, -self.max_exposure, self.max_exposure)
        
        return float(target_signal)
