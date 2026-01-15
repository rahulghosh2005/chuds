'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useAuth } from '@/lib/auth-context';
import { apiClient } from '@/lib/api-client';
import { Navbar } from '@/components/navigation/Navbar';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { DateRangePicker } from '@/components/strategy/DateRangePicker';
import { DateRangePicker as BacktestDateRangePicker } from '@/components/backtest/DateRangePicker';
import { Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import type { Strategy } from '@/types/strategy';
import type { Model } from '@/types/model';
import type { BacktestCreateRequest } from '@/types/backtest';

const backtestSchema = z.object({
  strategy_id: z.string().uuid('Please select a strategy'),
  model_id: z.string().uuid().optional().nullable(),
  start_date: z.string().min(1, 'Start date is required'),
  end_date: z.string().min(1, 'End date is required'),
  initial_capital: z.number().positive('Initial capital must be positive'),
  walk_forward: z
    .object({
      train_window_days: z.number().positive(),
      test_window_days: z.number().positive(),
      step_size_days: z.number().positive(),
    })
    .optional()
    .nullable(),
  execution_config: z
    .object({
      commission_rate: z.number().min(0).max(1),
      slippage_rate: z.number().min(0).max(1),
      commission_type: z.enum(['percentage', 'fixed']).default('percentage'),
    })
    .optional(),
  risk_map_config: z
    .object({
      neutral_zone: z.tuple([z.number(), z.number()]).optional(),
      position_scaler: z.string().optional(),
      max_exposure: z.number().optional(),
    })
    .optional(),
}).refine((data) => new Date(data.start_date) < new Date(data.end_date), {
  message: 'End date must be after start date',
  path: ['end_date'],
});

type BacktestFormData = z.infer<typeof backtestSchema>;

export default function NewBacktestPage() {
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [selectedStrategyId, setSelectedStrategyId] = useState<string>('');
  const [useWalkForward, setUseWalkForward] = useState(false);
  const [showWalkForward, setShowWalkForward] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const form = useForm<BacktestFormData>({
    resolver: zodResolver(backtestSchema),
    defaultValues: {
      strategy_id: '',
      model_id: null,
      start_date: '',
      end_date: '',
      initial_capital: 100000,
      walk_forward: null,
      execution_config: {
        commission_rate: 0.001,
        slippage_rate: 0.0005,
        commission_type: 'percentage',
      },
      risk_map_config: {},
    },
  });

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated) {
      fetchData();
    }
  }, [isAuthenticated, authLoading, router]);

  useEffect(() => {
    // When strategy changes, load models for that strategy
    const strategyId = form.watch('strategy_id');
    if (strategyId) {
      setSelectedStrategyId(strategyId);
      fetchModels(strategyId);
    } else {
      setModels([]);
    }
  }, [form.watch('strategy_id')]);

  const fetchData = async () => {
    try {
      const strategiesData = await apiClient.listStrategies();
      setStrategies(strategiesData);
    } catch (err) {
      console.error('Failed to fetch strategies:', err);
      setError('Failed to load strategies. Please try again.');
    }
  };

  const fetchModels = async (strategyId: string) => {
    try {
      const modelsData = await apiClient.listModels(strategyId);
      // Filter only trained models
      const trainedModels = modelsData.filter((m) => m.status === 'trained');
      setModels(trainedModels);
    } catch (err) {
      console.error('Failed to fetch models:', err);
    }
  };

  const onSubmit = async (data: BacktestFormData) => {
    try {
      setLoading(true);
      setError(null);

      const backtestRequest: BacktestCreateRequest = {
        strategy_id: data.strategy_id,
        model_id: useWalkForward ? null : data.model_id || null,
        start_date: data.start_date,
        end_date: data.end_date,
        initial_capital: data.initial_capital,
        walk_forward: useWalkForward ? data.walk_forward : null,
        execution_config: data.execution_config,
        risk_map_config: data.risk_map_config,
      };

      const backtest = await apiClient.createBacktest(backtestRequest);

      // Redirect to backtest detail page
      router.push(`/backtests/${backtest.id}`);
    } catch (err: unknown) {
      console.error('Failed to create backtest:', err);
      if (err instanceof Error) {
        setError(err.message || 'Failed to create backtest. Please try again.');
      } else {
        setError('An unexpected error occurred. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-gray-400" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-4xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0">
          <Card>
            <CardHeader>
              <CardTitle>Create New Backtest</CardTitle>
              <CardDescription>
                Configure and run a backtest for your strategy
              </CardDescription>
            </CardHeader>
            <CardContent>
              {error && (
                <div className="rounded-md bg-red-50 p-4 mb-6">
                  <div className="flex">
                    <div className="ml-3">
                      <h3 className="text-sm font-medium text-red-800">{error}</h3>
                    </div>
                  </div>
                </div>
              )}

              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
                {/* Strategy Selector */}
                <div>
                  <Label htmlFor="strategy_id">
                    Strategy <span className="text-destructive">*</span>
                  </Label>
                  <Select
                    value={form.watch('strategy_id') || ''}
                    onValueChange={(value) => {
                      form.setValue('strategy_id', value);
                      form.setValue('model_id', null);
                    }}
                  >
                    <SelectTrigger className="mt-1">
                      <SelectValue placeholder="Select a strategy" />
                    </SelectTrigger>
                    <SelectContent>
                      {strategies.map((strategy) => (
                        <SelectItem key={strategy.id} value={strategy.id}>
                          {strategy.name} (v{strategy.version})
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {form.formState.errors.strategy_id && (
                    <p className="mt-1 text-sm text-destructive">
                      {form.formState.errors.strategy_id.message as string}
                    </p>
                  )}
                </div>

                {/* Walk-Forward Toggle */}
                <div>
                  <div className="flex items-center justify-between">
                    <div>
                      <Label>Walk-Forward Backtest</Label>
                      <p className="text-sm text-muted-foreground mt-1">
                        Train model on rolling windows and test on out-of-sample data
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setUseWalkForward(!useWalkForward);
                        setShowWalkForward(!showWalkForward);
                        if (!useWalkForward) {
                          form.setValue('model_id', null);
                        }
                      }}
                    >
                      {useWalkForward ? 'Enabled' : 'Disabled'}
                    </Button>
                  </div>
                </div>

                {/* Model Selector (only if not walk-forward) */}
                {!useWalkForward && (
                  <div>
                    <Label htmlFor="model_id">
                      Model (Optional)
                    </Label>
                    <Select
                      value={form.watch('model_id') || ''}
                      onValueChange={(value) => form.setValue('model_id', value)}
                      disabled={models.length === 0}
                    >
                      <SelectTrigger className="mt-1">
                        <SelectValue placeholder={models.length === 0 ? 'No trained models available' : 'Select a model (optional)'} />
                      </SelectTrigger>
                      <SelectContent>
                        {models.map((model) => (
                          <SelectItem key={model.id} value={model.id}>
                            Version {model.version} - {model.architecture}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    {models.length === 0 && selectedStrategyId && (
                      <p className="mt-1 text-sm text-muted-foreground">
                        No trained models available for this strategy. Walk-forward mode will train models automatically.
                      </p>
                    )}
                  </div>
                )}

                {/* Date Range */}
                <BacktestDateRangePicker
                  form={form}
                  startDateField="start_date"
                  endDateField="end_date"
                />

                {/* Initial Capital */}
                <div>
                  <Label htmlFor="initial_capital">
                    Initial Capital ($) <span className="text-destructive">*</span>
                  </Label>
                  <Input
                    id="initial_capital"
                    type="number"
                    step="1000"
                    min="1000"
                    {...form.register('initial_capital', { valueAsNumber: true })}
                    className="mt-1"
                  />
                  {form.formState.errors.initial_capital && (
                    <p className="mt-1 text-sm text-destructive">
                      {form.formState.errors.initial_capital.message as string}
                    </p>
                  )}
                </div>

                {/* Execution Config */}
                <div className="space-y-4 border-t pt-4">
                  <Label className="text-base font-semibold">Execution Configuration</Label>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <Label htmlFor="commission_rate">
                        Commission Rate (%)
                      </Label>
                      <Input
                        id="commission_rate"
                        type="number"
                        step="0.001"
                        min="0"
                        max="1"
                        {...form.register('execution_config.commission_rate', { valueAsNumber: true })}
                        defaultValue={0.001}
                        className="mt-1"
                      />
                    </div>
                    <div>
                      <Label htmlFor="slippage_rate">
                        Slippage Rate (%)
                      </Label>
                      <Input
                        id="slippage_rate"
                        type="number"
                        step="0.0001"
                        min="0"
                        max="1"
                        {...form.register('execution_config.slippage_rate', { valueAsNumber: true })}
                        defaultValue={0.0005}
                        className="mt-1"
                      />
                    </div>
                  </div>
                </div>

                {/* Walk-Forward Config (Collapsible) */}
                {useWalkForward && (
                  <div className="border-t pt-4">
                    <Button
                      type="button"
                      variant="ghost"
                      onClick={() => setShowWalkForward(!showWalkForward)}
                      className="w-full justify-between"
                    >
                      <Label className="text-base font-semibold">Walk-Forward Configuration</Label>
                      {showWalkForward ? (
                        <ChevronUp className="h-4 w-4" />
                      ) : (
                        <ChevronDown className="h-4 w-4" />
                      )}
                    </Button>
                    {showWalkForward && (
                      <div className="mt-4 space-y-4 pl-4 border-l-2">
                        <div className="grid grid-cols-3 gap-4">
                          <div>
                            <Label htmlFor="train_window_days">
                              Train Window (days) <span className="text-destructive">*</span>
                            </Label>
                            <Input
                              id="train_window_days"
                              type="number"
                              min="1"
                              {...form.register('walk_forward.train_window_days', { valueAsNumber: true })}
                              defaultValue={365}
                              className="mt-1"
                            />
                          </div>
                          <div>
                            <Label htmlFor="test_window_days">
                              Test Window (days) <span className="text-destructive">*</span>
                            </Label>
                            <Input
                              id="test_window_days"
                              type="number"
                              min="1"
                              {...form.register('walk_forward.test_window_days', { valueAsNumber: true })}
                              defaultValue={90}
                              className="mt-1"
                            />
                          </div>
                          <div>
                            <Label htmlFor="step_size_days">
                              Step Size (days) <span className="text-destructive">*</span>
                            </Label>
                            <Input
                              id="step_size_days"
                              type="number"
                              min="1"
                              {...form.register('walk_forward.step_size_days', { valueAsNumber: true })}
                              defaultValue={30}
                              className="mt-1"
                            />
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Submit Button */}
                <div className="flex justify-end gap-4 pt-4 border-t">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => router.back()}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={loading}>
                    {loading ? (
                      <>
                        <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        Creating...
                      </>
                    ) : (
                      'Create Backtest'
                    )}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
