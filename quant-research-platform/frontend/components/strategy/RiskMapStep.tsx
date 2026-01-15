import React from 'react';
import { UseFormReturn } from 'react-hook-form';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

interface RiskMapStepProps {
  form: UseFormReturn<any>;
}

export function RiskMapStep({ form }: RiskMapStepProps) {
  const neutralZone = form.watch('risk_map.neutral_zone') || [-0.001, 0.001];
  const maxExposure = form.watch('risk_map.max_exposure') || 1.0;

  const setNeutralZone = (index: number, value: number) => {
    const newZone = [...neutralZone];
    newZone[index] = value;
    form.setValue('risk_map.neutral_zone', newZone);
  };

  return (
    <div className="space-y-6">
      <div>
        <Label className="text-base font-semibold">
          Neutral Zone (Deadband)
        </Label>
        <p className="text-sm text-muted-foreground mt-1 mb-4">
          Forecasts within this range will result in zero position (no trading)
        </p>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label htmlFor="neutral_lower">Lower Bound</Label>
            <Input
              id="neutral_lower"
              type="number"
              step="0.001"
              value={neutralZone[0]}
              onChange={(e) => setNeutralZone(0, parseFloat(e.target.value) || 0)}
              className="mt-1"
            />
          </div>
          <div>
            <Label htmlFor="neutral_upper">Upper Bound</Label>
            <Input
              id="neutral_upper"
              type="number"
              step="0.001"
              value={neutralZone[1]}
              onChange={(e) => setNeutralZone(1, parseFloat(e.target.value) || 0)}
              className="mt-1"
            />
          </div>
        </div>
        {neutralZone[0] >= neutralZone[1] && (
          <p className="mt-2 text-sm text-destructive">
            Lower bound must be less than upper bound
          </p>
        )}
      </div>

      <div>
        <Label htmlFor="position_scaler">
          Position Scaler <span className="text-destructive">*</span>
        </Label>
        <Select
          value={form.watch('risk_map.position_scaler') || 'inverse_volatility'}
          onValueChange={(value) => form.setValue('risk_map.position_scaler', value)}
        >
          <SelectTrigger className="mt-1">
            <SelectValue placeholder="Select position scaler" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="inverse_volatility">Inverse Volatility</SelectItem>
            <SelectItem value="fixed">Fixed</SelectItem>
          </SelectContent>
        </Select>
        <p className="mt-1 text-xs text-muted-foreground">
          Inverse Volatility: Larger positions in low volatility, smaller in high volatility
        </p>
        {form.formState.errors?.risk_map?.position_scaler && (
          <p className="mt-1 text-sm text-destructive">
            {form.formState.errors.risk_map.position_scaler.message as string}
          </p>
        )}
      </div>

      <div>
        <Label htmlFor="max_exposure">
          Max Exposure <span className="text-destructive">*</span>
        </Label>
        <div className="mt-1 space-y-2">
          <Input
            id="max_exposure"
            type="number"
            step="0.1"
            min="0"
            max="1"
            {...form.register('risk_map.max_exposure', { valueAsNumber: true })}
            defaultValue={maxExposure}
          />
          <input
            type="range"
            min="0"
            max="1"
            step="0.1"
            value={maxExposure}
            onChange={(e) => form.setValue('risk_map.max_exposure', parseFloat(e.target.value))}
            className="w-full"
          />
          <p className="text-xs text-muted-foreground">
            Maximum position exposure: {Math.round(maxExposure * 100)}% of portfolio
          </p>
        </div>
        {form.formState.errors?.risk_map?.max_exposure && (
          <p className="mt-1 text-sm text-destructive">
            {form.formState.errors.risk_map.max_exposure.message as string}
          </p>
        )}
      </div>

      <div>
        <Label htmlFor="max_turnover">Max Turnover Per Day (Optional)</Label>
        <Input
          id="max_turnover"
          type="number"
          step="0.1"
          min="0"
          {...form.register('risk_map.max_turnover_per_day', { valueAsNumber: true })}
          placeholder="Leave empty for no limit"
          className="mt-1"
        />
        <p className="mt-1 text-xs text-muted-foreground">
          Maximum daily position change (as fraction of portfolio). Empty = no limit.
        </p>
      </div>
    </div>
  );
}
