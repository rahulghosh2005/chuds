export interface PaperSession {
  id: string;
  user_id: string;
  strategy_id: string;
  model_id?: string | null;
  initial_capital: number;
  current_equity: number;
  status: 'active' | 'paused' | 'stopped';
  started_at: string;
  stopped_at?: string | null;
}

export interface PaperOrder {
  id: string;
  session_id: string;
  symbol: string;
  side: 'buy' | 'sell';
  quantity: number;
  order_type: 'market' | 'limit';
  limit_price?: number | null;
  status: 'pending' | 'filled' | 'cancelled' | 'rejected';
  filled_price?: number | null;
  filled_at?: string | null;
  commission: number;
  slippage: number;
  created_at: string;
}

export interface PaperPosition {
  id: string;
  session_id: string;
  symbol: string;
  quantity: number;
  avg_entry_price: number;
  current_price?: number | null;
  unrealized_pnl?: number | null;
  updated_at: string;
}

export interface PaperSessionCreateRequest {
  strategy_id: string;
  model_id?: string | null;
  initial_capital: number;
}
