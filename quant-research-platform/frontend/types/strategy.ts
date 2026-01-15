export interface FeatureConfig {
  technical_indicators: string[];
  custom_features?: string[] | null;
}

export interface ModelConfig {
  architecture: string;
  hidden_channels: number[];
  kernel_size: number;
  dropout: number;
  output_type: string; // "distribution" | "classification"
}

export interface RiskMap {
  neutral_zone: [number, number];
  position_scaler: string; // "inverse_volatility" | "fixed"
  max_exposure: number;
  max_turnover_per_day?: number | null;
}

export interface StrategyConfig {
  name: string;
  description?: string | null;
  symbols: string[];
  timeframe: string; // "1d" | "1h" | "15m"
  lookback_window?: number;
  feature_config: FeatureConfig;
  model_config: ModelConfig;
  risk_map: RiskMap;
}

export interface Strategy {
  id: string;
  name: string;
  config: StrategyConfig;
  version: number;
  created_at: string;
  updated_at?: string;
}
