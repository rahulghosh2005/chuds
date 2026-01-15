from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class FeatureConfig(BaseModel):
    """Configuration for feature engineering."""
    technical_indicators: list[str]
    custom_features: list[str] | None = None


class ModelConfig(BaseModel):
    """Configuration for model architecture and training."""
    architecture: str = "tcn"
    hidden_channels: list[int]
    kernel_size: int
    dropout: float
    output_type: str  # "distribution" or "classification"


class RiskMap(BaseModel):
    """Risk management configuration."""
    neutral_zone: tuple[float, float]
    position_scaler: str  # "inverse_volatility" or "fixed"
    max_exposure: float
    max_turnover_per_day: float | None = None


class StrategyConfig(BaseModel):
    """Complete strategy configuration."""
    name: str
    description: str | None = None
    symbols: list[str]
    timeframe: str  # "1d", "1h", "15m"
    lookback_window: int = 64
    feature_config: FeatureConfig
    model_settings: ModelConfig = Field(..., alias="model_config")
    risk_map: RiskMap

    model_config = ConfigDict(populate_by_name=True)


class StrategyResponse(BaseModel):
    """Schema for strategy response."""
    id: UUID
    name: str
    config: dict
    version: int
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
