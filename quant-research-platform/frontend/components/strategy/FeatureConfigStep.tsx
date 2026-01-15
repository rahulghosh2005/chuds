import React from 'react';
import { UseFormReturn } from 'react-hook-form';
import { Label } from '@/components/ui/label';
import { Card, CardContent } from '@/components/ui/card';

interface FeatureConfigStepProps {
  form: UseFormReturn<any>;
}

const TECHNICAL_INDICATORS = [
  { id: 'rsi', label: 'RSI (Relative Strength Index)', default: true },
  { id: 'macd', label: 'MACD (Moving Average Convergence Divergence)', default: true },
  { id: 'bollinger', label: 'Bollinger Bands', default: true },
  { id: 'atr', label: 'ATR (Average True Range)', default: true },
  { id: 'sma', label: 'SMA (Simple Moving Average)', default: false },
  { id: 'ema', label: 'EMA (Exponential Moving Average)', default: false },
  { id: 'momentum', label: 'Momentum', default: false },
  { id: 'stochastic', label: 'Stochastic Oscillator', default: false },
];

export function FeatureConfigStep({ form }: FeatureConfigStepProps) {
  const selectedIndicators = form.watch('feature_config.technical_indicators') || [];

  const toggleIndicator = (indicatorId: string) => {
    const current = selectedIndicators as string[];
    if (current.includes(indicatorId)) {
      form.setValue(
        'feature_config.technical_indicators',
        current.filter((id) => id !== indicatorId)
      );
    } else {
      form.setValue('feature_config.technical_indicators', [...current, indicatorId]);
    }
  };

  React.useEffect(() => {
    // Initialize with default indicators if empty
    if (selectedIndicators.length === 0) {
      const defaults = TECHNICAL_INDICATORS.filter((ind) => ind.default).map((ind) => ind.id);
      form.setValue('feature_config.technical_indicators', defaults);
    }
  }, [selectedIndicators.length, form]);

  return (
    <div className="space-y-4">
      <div>
        <Label className="text-base font-semibold">
          Technical Indicators <span className="text-destructive">*</span>
        </Label>
        <p className="text-sm text-muted-foreground mt-1 mb-4">
          Select the technical indicators to include in your strategy
        </p>
        <div className="grid gap-3 md:grid-cols-2">
          {TECHNICAL_INDICATORS.map((indicator) => {
            const isSelected = selectedIndicators.includes(indicator.id);
            return (
              <Card
                key={indicator.id}
                className={`cursor-pointer transition-colors ${
                  isSelected ? 'border-primary bg-primary/5' : ''
                }`}
                onClick={() => toggleIndicator(indicator.id)}
              >
                <CardContent className="p-4">
                  <div className="flex items-center space-x-3">
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => toggleIndicator(indicator.id)}
                      className="h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary"
                    />
                    <Label className="cursor-pointer font-normal flex-1">
                      {indicator.label}
                    </Label>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
        {form.formState.errors?.feature_config?.technical_indicators && (
          <p className="mt-2 text-sm text-destructive">
            {form.formState.errors.feature_config.technical_indicators.message as string}
          </p>
        )}
      </div>
    </div>
  );
}
