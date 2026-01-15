export interface WalkForwardConfig {
  train_window_days: number;
  test_window_days: number;
  step_size_days: number;
}

export interface BacktestConfig {
  strategy_id: string;
  model_id?: string | null;
  start_date: string;
  end_date: string;
  initial_capital: number;
  walk_forward?: WalkForwardConfig | null;
  execution_config?: {
    commission_rate?: number;
    slippage_rate?: number;
    commission_type?: string;
  };
  risk_map_config?: {
    neutral_zone?: [number, number];
    position_scaler?: string;
    max_exposure?: number;
    max_turnover_per_day?: number | null;
    volatility_window?: number;
  };
}

export interface BacktestMetrics {
  total_return: number;
  annualized_return: number;
  sharpe_ratio: number;
  max_drawdown: number;
  max_drawdown_period: number;
  win_rate: number;
  num_wins: number;
  num_losses: number;
  profit_factor?: number | null;
  num_trades: number;
  final_equity: number;
  initial_capital: number;
}

export interface Backtest {
  id: string;
  strategy_id: string;
  model_id?: string | null;
  config: BacktestConfig;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_equity?: number | null;
  metrics?: BacktestMetrics | null;
  status: string; // "queued" | "running" | "completed" | "error"
  error_message?: string | null;
  created_at: string;
  completed_at?: string | null;
}

export interface Trade {
  id: number;
  symbol: string;
  timestamp: string;
  side: string; // "buy" | "sell"
  quantity: number;
  price: number;
  commission: number;
  slippage: number;
  pnl?: number | null;
  position_before: number;
  position_after: number;
}

export interface EquitySnapshot {
  id: number;
  timestamp: string;
  equity: number;
  positions: Record<string, number>;
}

export interface BacktestCreateRequest {
  strategy_id: string;
  model_id?: string | null;
  start_date: string;
  end_date: string;
  initial_capital: number;
  walk_forward?: WalkForwardConfig | null;
  execution_config?: Record<string, unknown>;
  risk_map_config?: Record<string, unknown>;
}
