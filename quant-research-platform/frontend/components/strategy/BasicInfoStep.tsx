import React from 'react';
import { UseFormReturn } from 'react-hook-form';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { X } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface BasicInfoStepProps {
  form: UseFormReturn<any>;
  availableSymbols: string[];
}

export function BasicInfoStep({ form, availableSymbols }: BasicInfoStepProps) {
  const symbols = form.watch('symbols') || [];
  const [symbolInput, setSymbolInput] = React.useState('');

  const addSymbol = () => {
    const symbol = symbolInput.trim().toUpperCase();
    if (symbol && !symbols.includes(symbol)) {
      form.setValue('symbols', [...symbols, symbol]);
      setSymbolInput('');
    }
  };

  const removeSymbol = (symbolToRemove: string) => {
    form.setValue(
      'symbols',
      symbols.filter((s: string) => s !== symbolToRemove)
    );
  };

  const handleSymbolInputKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      addSymbol();
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Label htmlFor="name">
          Strategy Name <span className="text-destructive">*</span>
        </Label>
        <Input
          id="name"
          {...form.register('name')}
          placeholder="My Trading Strategy"
          className="mt-1"
        />
        {form.formState.errors.name && (
          <p className="mt-1 text-sm text-destructive">
            {form.formState.errors.name.message as string}
          </p>
        )}
      </div>

      <div>
        <Label htmlFor="description">Description</Label>
        <textarea
          id="description"
          {...form.register('description')}
          placeholder="Describe your strategy..."
          rows={4}
          className="flex min-h-[80px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 mt-1"
        />
      </div>

      <div>
        <Label htmlFor="symbols">
          Symbols <span className="text-destructive">*</span>
        </Label>
        <div className="mt-1 space-y-2">
          <div className="flex gap-2">
            <Input
              value={symbolInput}
              onChange={(e) => setSymbolInput(e.target.value)}
              onKeyDown={handleSymbolInputKeyDown}
              placeholder="Enter symbol (e.g., AAPL)"
              className="flex-1"
            />
            <Button type="button" onClick={addSymbol} variant="outline">
              Add
            </Button>
          </div>
          {symbols.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {symbols.map((symbol: string) => (
                <Badge key={symbol} variant="secondary" className="gap-1">
                  {symbol}
                  <button
                    type="button"
                    onClick={() => removeSymbol(symbol)}
                    className="ml-1 hover:text-destructive"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          )}
          {form.formState.errors.symbols && (
            <p className="text-sm text-destructive">
              {form.formState.errors.symbols.message as string}
            </p>
          )}
        </div>
      </div>

      <div>
        <Label htmlFor="timeframe">
          Timeframe <span className="text-destructive">*</span>
        </Label>
        <Select
          value={form.watch('timeframe') || ''}
          onValueChange={(value) => form.setValue('timeframe', value)}
        >
          <SelectTrigger className="mt-1">
            <SelectValue placeholder="Select timeframe" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="1d">Daily (1d)</SelectItem>
            <SelectItem value="1h">Hourly (1h)</SelectItem>
            <SelectItem value="15m">15 Minutes (15m)</SelectItem>
            <SelectItem value="5m">5 Minutes (5m)</SelectItem>
          </SelectContent>
        </Select>
        {form.formState.errors.timeframe && (
          <p className="mt-1 text-sm text-destructive">
            {form.formState.errors.timeframe.message as string}
          </p>
        )}
      </div>
    </div>
  );
}
