import React from 'react';
import { UseFormReturn } from 'react-hook-form';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Calendar, ChevronLeft } from 'lucide-react';
import { cn } from '@/lib/utils';

interface DateRangePickerProps {
  form: UseFormReturn<any>;
  startDateField: string;
  endDateField: string;
  className?: string;
  presets?: { label: string; days: number }[];
}

const DEFAULT_PRESETS = [
  { label: '1 Year', days: 365 },
  { label: '2 Years', days: 730 },
  { label: '5 Years', days: 1825 },
];

export function DateRangePicker({
  form,
  startDateField,
  endDateField,
  className,
  presets = DEFAULT_PRESETS,
}: DateRangePickerProps) {
  const startDate = form.watch(startDateField);
  const endDate = form.watch(endDateField);

  const applyPreset = (days: number) => {
    const end = new Date();
    const start = new Date();
    start.setDate(end.getDate() - days);

    form.setValue(startDateField, start.toISOString().split('T')[0]);
    form.setValue(endDateField, end.toISOString().split('T')[0]);
  };

  const isValidRange = () => {
    if (!startDate || !endDate) return true;
    return new Date(startDate) < new Date(endDate);
  };

  const error = form.formState.errors[endDateField];

  return (
    <div className={cn('space-y-4', className)}>
      <div>
        <Label>
          Date Range <span className="text-destructive">*</span>
        </Label>
        <div className="grid grid-cols-2 gap-4 mt-2">
          <div>
            <Label htmlFor={startDateField} className="text-xs text-muted-foreground">
              Start Date
            </Label>
            <Input
              id={startDateField}
              type="date"
              {...form.register(startDateField)}
              className="mt-1"
            />
            {form.formState.errors[startDateField] && (
              <p className="mt-1 text-sm text-destructive">
                {form.formState.errors[startDateField].message as string}
              </p>
            )}
          </div>
          <div>
            <Label htmlFor={endDateField} className="text-xs text-muted-foreground">
              End Date
            </Label>
            <Input
              id={endDateField}
              type="date"
              {...form.register(endDateField)}
              className={cn('mt-1', !isValidRange() && 'border-destructive')}
            />
            {(!isValidRange() || error) && (
              <p className="mt-1 text-sm text-destructive">
                {error?.message as string || 'End date must be after start date'}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Presets */}
      <div>
        <Label className="text-xs text-muted-foreground mb-2 block">Quick Presets</Label>
        <div className="flex gap-2">
          {presets.map((preset) => (
            <Button
              key={preset.label}
              type="button"
              variant="outline"
              size="sm"
              onClick={() => applyPreset(preset.days)}
            >
              {preset.label}
            </Button>
          ))}
        </div>
      </div>
    </div>
  );
}
