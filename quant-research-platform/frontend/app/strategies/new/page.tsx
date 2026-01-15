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
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { BasicInfoStep } from '@/components/strategy/BasicInfoStep';
import { FeatureConfigStep } from '@/components/strategy/FeatureConfigStep';
import { ModelConfigStep } from '@/components/strategy/ModelConfigStep';
import { RiskMapStep } from '@/components/strategy/RiskMapStep';
import { Loader2, ChevronLeft, ChevronRight, Save } from 'lucide-react';
import type { StrategyConfig } from '@/types/strategy';

const STEPS = [
  { id: 1, name: 'Basic Info', component: 'BasicInfo' },
  { id: 2, name: 'Features', component: 'FeatureConfig' },
  { id: 3, name: 'Model', component: 'ModelConfig' },
  { id: 4, name: 'Risk Map', component: 'RiskMap' },
] as const;

const DRAFT_KEY = 'strategy_draft';

const strategySchema = z.object({
  name: z.string().min(1, 'Name is required').max(100, 'Name must be less than 100 characters'),
  description: z.string().optional().nullable(),
  symbols: z.array(z.string()).min(1, 'At least one symbol is required'),
  timeframe: z.enum(['1d', '1h', '15m', '5m'], {
    required_error: 'Timeframe is required',
  }),
  lookback_window: z.number().int().min(1).max(512).default(64),
  feature_config: z.object({
    technical_indicators: z.array(z.string()).min(1, 'At least one technical indicator is required'),
    custom_features: z.array(z.string()).optional().nullable(),
  }),
  model_config: z.object({
    architecture: z.string().default('tcn'),
    hidden_channels: z.array(z.number()).min(1, 'At least one hidden channel is required'),
    kernel_size: z.number().int().min(1).max(11).default(3),
    dropout: z.number().min(0).max(1).default(0.2),
    output_type: z.enum(['distribution', 'classification']).default('distribution'),
  }),
  risk_map: z.object({
    neutral_zone: z
      .tuple([z.number(), z.number()])
      .refine(([lower, upper]) => lower < upper, {
        message: 'Lower bound must be less than upper bound',
      }),
    position_scaler: z.enum(['inverse_volatility', 'fixed']).default('inverse_volatility'),
    max_exposure: z.number().min(0).max(1).default(1.0),
    max_turnover_per_day: z.number().min(0).optional().nullable(),
  }),
});

type StrategyFormData = z.infer<typeof strategySchema>;

export default function NewStrategyPage() {
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [currentStep, setCurrentStep] = useState(1);
  const [availableSymbols, setAvailableSymbols] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const form = useForm<StrategyFormData>({
    resolver: zodResolver(strategySchema),
    defaultValues: {
      name: '',
      description: null,
      symbols: [],
      timeframe: '1d',
      lookback_window: 64,
      feature_config: {
        technical_indicators: [],
        custom_features: null,
      },
      model_config: {
        architecture: 'tcn',
        hidden_channels: [32, 64, 128],
        kernel_size: 3,
        dropout: 0.2,
        output_type: 'distribution',
      },
      risk_map: {
        neutral_zone: [-0.001, 0.001],
        position_scaler: 'inverse_volatility',
        max_exposure: 1.0,
        max_turnover_per_day: null,
      },
    },
  });

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated) {
      // Load draft from localStorage
      const draft = localStorage.getItem(DRAFT_KEY);
      if (draft) {
        try {
          const draftData = JSON.parse(draft);
          form.reset(draftData);
        } catch (err) {
          console.error('Failed to load draft:', err);
        }
      }

      // Fetch available symbols
      apiClient
        .getSymbols()
        .then(setAvailableSymbols)
        .catch((err) => {
          console.error('Failed to fetch symbols:', err);
          // Continue without symbols - user can type them manually
        });
    }
  }, [isAuthenticated, authLoading, router, form]);

  // Auto-save draft to localStorage on form changes
  useEffect(() => {
    const subscription = form.watch((data) => {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(data));
    });
    return () => subscription.unsubscribe();
  }, [form]);

  const saveDraft = () => {
    const formData = form.getValues();
    localStorage.setItem(DRAFT_KEY, JSON.stringify(formData));
    setSaving(true);
    setTimeout(() => setSaving(false), 1000);
  };

  const clearDraft = () => {
    localStorage.removeItem(DRAFT_KEY);
    form.reset();
  };

  const validateStep = async (step: number): Promise<boolean> => {
    let fieldsToValidate: (keyof StrategyFormData)[] = [];

    switch (step) {
      case 1:
        fieldsToValidate = ['name', 'symbols', 'timeframe'];
        break;
      case 2:
        fieldsToValidate = ['feature_config.technical_indicators'];
        break;
      case 3:
        fieldsToValidate = [
          'model_config.architecture',
          'model_config.hidden_channels',
          'model_config.kernel_size',
          'model_config.dropout',
          'model_config.output_type',
        ];
        break;
      case 4:
        fieldsToValidate = ['risk_map.neutral_zone', 'risk_map.position_scaler', 'risk_map.max_exposure'];
        break;
    }

    const result = await form.trigger(fieldsToValidate as any);
    return result;
  };

  const handleNext = async () => {
    const isValid = await validateStep(currentStep);
    if (isValid && currentStep < STEPS.length) {
      setCurrentStep(currentStep + 1);
      setError(null);
    }
  };

  const handleBack = () => {
    if (currentStep > 1) {
      setCurrentStep(currentStep - 1);
      setError(null);
    }
  };

  const onSubmit = async (data: StrategyFormData) => {
    try {
      setLoading(true);
      setError(null);

      // Transform form data to match API schema
      const strategyConfig: StrategyConfig = {
        name: data.name,
        description: data.description || null,
        symbols: data.symbols,
        timeframe: data.timeframe,
        lookback_window: data.lookback_window,
        feature_config: data.feature_config,
        model_config: data.model_config,
        risk_map: data.risk_map,
      };

      const strategy = await apiClient.createStrategy(strategyConfig);

      // Clear draft on success
      localStorage.removeItem(DRAFT_KEY);

      // Redirect to strategy detail page
      router.push(`/strategies/${strategy.id}`);
    } catch (err: unknown) {
      console.error('Failed to create strategy:', err);
      if (err instanceof Error) {
        setError(err.message || 'Failed to create strategy. Please try again.');
      } else {
        setError('An unexpected error occurred. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleFinalSubmit = async () => {
    const isValid = await form.trigger();
    if (isValid) {
      await form.handleSubmit(onSubmit)();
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

  const currentStepInfo = STEPS[currentStep - 1];

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-4xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0">
          {/* Progress Indicator */}
          <div className="mb-8">
            <div className="flex items-center justify-between mb-2">
              {STEPS.map((step, index) => (
                <React.Fragment key={step.id}>
                  <div className="flex flex-col items-center flex-1">
                    <div
                      className={`w-10 h-10 rounded-full flex items-center justify-center font-semibold ${
                        currentStep > step.id
                          ? 'bg-primary text-white'
                          : currentStep === step.id
                          ? 'bg-primary text-white ring-2 ring-primary ring-offset-2'
                          : 'bg-gray-200 text-gray-600'
                      }`}
                    >
                      {currentStep > step.id ? '✓' : step.id}
                    </div>
                    <span
                      className={`mt-2 text-xs font-medium ${
                        currentStep >= step.id ? 'text-gray-900' : 'text-gray-500'
                      }`}
                    >
                      {step.name}
                    </span>
                  </div>
                  {index < STEPS.length - 1 && (
                    <div
                      className={`h-1 flex-1 mx-2 rounded ${
                        currentStep > step.id ? 'bg-primary' : 'bg-gray-200'
                      }`}
                    />
                  )}
                </React.Fragment>
              ))}
            </div>
          </div>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Create New Strategy</CardTitle>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={saveDraft}
                  disabled={saving}
                >
                  <Save className="h-4 w-4 mr-2" />
                  {saving ? 'Saved!' : 'Save Draft'}
                </Button>
              </div>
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
                {currentStep === 1 && (
                  <BasicInfoStep form={form} availableSymbols={availableSymbols} />
                )}
                {currentStep === 2 && <FeatureConfigStep form={form} />}
                {currentStep === 3 && <ModelConfigStep form={form} />}
                {currentStep === 4 && <RiskMapStep form={form} />}

                {/* Navigation Buttons */}
                <div className="flex justify-between pt-6 border-t">
                  <div>
                    {currentStep > 1 && (
                      <Button type="button" variant="outline" onClick={handleBack}>
                        <ChevronLeft className="h-4 w-4 mr-2" />
                        Back
                      </Button>
                    )}
                  </div>
                  <div className="flex gap-2">
                    {currentStep < STEPS.length ? (
                      <Button type="button" onClick={handleNext}>
                        Next
                        <ChevronRight className="h-4 w-4 ml-2" />
                      </Button>
                    ) : (
                      <Button type="button" onClick={handleFinalSubmit} disabled={loading}>
                        {loading ? (
                          <>
                            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                            Creating...
                          </>
                        ) : (
                          'Create Strategy'
                        )}
                      </Button>
                    )}
                  </div>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
