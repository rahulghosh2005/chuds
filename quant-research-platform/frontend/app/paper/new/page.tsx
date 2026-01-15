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
import { Loader2 } from 'lucide-react';
import type { Strategy } from '@/types/strategy';
import type { Model } from '@/types/model';
import type { PaperSessionCreateRequest } from '@/types/paper';

const paperSessionSchema = z.object({
  strategy_id: z.string().uuid('Please select a strategy'),
  model_id: z.string().uuid().optional().nullable(),
  initial_capital: z.number().positive('Initial capital must be positive').min(1000, 'Minimum capital is $1,000'),
});

type PaperSessionFormData = z.infer<typeof paperSessionSchema>;

export default function NewPaperSessionPage() {
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [selectedStrategyId, setSelectedStrategyId] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const form = useForm<PaperSessionFormData>({
    resolver: zodResolver(paperSessionSchema),
    defaultValues: {
      strategy_id: '',
      model_id: null,
      initial_capital: 100000,
    },
  });

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated) {
      fetchStrategies();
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

  const fetchStrategies = async () => {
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
      // Auto-select first model if available
      if (trainedModels.length > 0 && !form.watch('model_id')) {
        form.setValue('model_id', trainedModels[0].id);
      }
    } catch (err) {
      console.error('Failed to fetch models:', err);
    }
  };

  const onSubmit = async (data: PaperSessionFormData) => {
    try {
      setLoading(true);
      setError(null);

      const sessionRequest: PaperSessionCreateRequest = {
        strategy_id: data.strategy_id,
        model_id: data.model_id || null,
        initial_capital: data.initial_capital,
      };

      const session = await apiClient.createPaperSession(sessionRequest);

      // Redirect to session detail page
      router.push(`/paper/${session.id}`);
    } catch (err: unknown) {
      console.error('Failed to create paper session:', err);
      if (err instanceof Error) {
        setError(err.message || 'Failed to create paper trading session. Please try again.');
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
              <CardTitle>Start Paper Trading Session</CardTitle>
              <CardDescription>
                Start a new paper trading session to test your strategy with simulated trading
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

                {/* Model Selector */}
                <div>
                  <Label htmlFor="model_id">
                    Model (Optional)
                  </Label>
                  <Select
                    value={form.watch('model_id') || ''}
                    onValueChange={(value) => form.setValue('model_id', value)}
                    disabled={models.length === 0 || !selectedStrategyId}
                  >
                    <SelectTrigger className="mt-1">
                      <SelectValue
                        placeholder={
                          !selectedStrategyId
                            ? 'Select a strategy first'
                            : models.length === 0
                            ? 'No trained models available'
                            : 'Select a model (optional)'
                        }
                      />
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
                      No trained models available for this strategy. You can still start a session without a model.
                    </p>
                  )}
                </div>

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
                    placeholder="100000"
                  />
                  <p className="mt-1 text-xs text-muted-foreground">
                    Minimum: $1,000
                  </p>
                  {form.formState.errors.initial_capital && (
                    <p className="mt-1 text-sm text-destructive">
                      {form.formState.errors.initial_capital.message as string}
                    </p>
                  )}
                </div>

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
                      'Start Paper Trading'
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
