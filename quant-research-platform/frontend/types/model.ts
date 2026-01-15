export interface Model {
  id: string;
  strategy_id: string;
  version: number;
  architecture: string;
  hyperparameters: Record<string, unknown>;
  training_config: Record<string, unknown>;
  train_start_date: string;
  train_end_date: string;
  val_metrics?: Record<string, unknown> | null;
  artifact_path: string;
  status: string; // "training" | "trained" | "failed"
  trained_at?: string | null;
  created_at: string;
}

export interface TrainConfig {
  batch_size?: number;
  learning_rate?: number;
  epochs?: number;
  early_stopping_patience?: number;
  seed?: number;
}

export interface TrainRequest {
  strategy_id: string;
  train_start_date: string;
  train_end_date: string;
  train_config?: TrainConfig;
}

export interface TrainResponse {
  task_id: string;
  status: string;
  strategy_id: string;
}

export interface ModelMetrics {
  model_id: string;
  val_metrics?: Record<string, unknown> | null;
  status: string;
  trained_at?: string | null;
}

export interface PredictRequest {
  features: number[][]; // [batch, seq_len, features]
}

export interface PredictResponse {
  model_id: string;
  prediction: number[];
  message?: string;
}
