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

interface ModelConfigStepProps {
  form: UseFormReturn<any>;
}

export function ModelConfigStep({ form }: ModelConfigStepProps) {
  const hiddenChannels = form.watch('model_config.hidden_channels') || [32, 64, 128];
  const [channelInput, setChannelInput] = React.useState('');

  const addChannel = () => {
    const channel = parseInt(channelInput);
    if (!isNaN(channel) && channel > 0 && !hiddenChannels.includes(channel)) {
      form.setValue('model_config.hidden_channels', [...hiddenChannels, channel].sort((a, b) => a - b));
      setChannelInput('');
    }
  };

  const removeChannel = (channelToRemove: number) => {
    form.setValue(
      'model_config.hidden_channels',
      hiddenChannels.filter((c: number) => c !== channelToRemove)
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <Label htmlFor="architecture">
          Architecture <span className="text-destructive">*</span>
        </Label>
        <Select
          value={form.watch('model_config.architecture') || 'tcn'}
          onValueChange={(value) => form.setValue('model_config.architecture', value)}
        >
          <SelectTrigger className="mt-1">
            <SelectValue placeholder="Select architecture" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="tcn">TCN (Temporal Convolutional Network)</SelectItem>
          </SelectContent>
        </Select>
        {form.formState.errors?.model_config?.architecture && (
          <p className="mt-1 text-sm text-destructive">
            {form.formState.errors.model_config.architecture.message as string}
          </p>
        )}
      </div>

      <div>
        <Label htmlFor="hidden_channels">
          Hidden Channels <span className="text-destructive">*</span>
        </Label>
        <p className="text-sm text-muted-foreground mt-1 mb-2">
          Specify the number of channels for each layer (e.g., 32, 64, 128)
        </p>
        <div className="flex gap-2 mb-2">
          <Input
            type="number"
            value={channelInput}
            onChange={(e) => setChannelInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                addChannel();
              }
            }}
            placeholder="Enter number of channels"
            className="flex-1"
            min="1"
          />
          <Button type="button" onClick={addChannel} variant="outline">
            Add
          </Button>
        </div>
        {hiddenChannels.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {hiddenChannels.map((channel: number) => (
              <Badge key={channel} variant="secondary" className="gap-1">
                {channel}
                <button
                  type="button"
                  onClick={() => removeChannel(channel)}
                  className="ml-1 hover:text-destructive"
                >
                  <X className="h-3 w-3" />
                </button>
              </Badge>
            ))}
          </div>
        )}
        {form.formState.errors?.model_config?.hidden_channels && (
          <p className="mt-2 text-sm text-destructive">
            {form.formState.errors.model_config.hidden_channels.message as string}
          </p>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <Label htmlFor="kernel_size">
            Kernel Size <span className="text-destructive">*</span>
          </Label>
          <Input
            id="kernel_size"
            type="number"
            {...form.register('model_config.kernel_size', { valueAsNumber: true })}
            defaultValue={form.watch('model_config.kernel_size') || 3}
            min="1"
            max="11"
            className="mt-1"
          />
          {form.formState.errors?.model_config?.kernel_size && (
            <p className="mt-1 text-sm text-destructive">
              {form.formState.errors.model_config.kernel_size.message as string}
            </p>
          )}
        </div>

        <div>
          <Label htmlFor="dropout">
            Dropout <span className="text-destructive">*</span>
          </Label>
          <Input
            id="dropout"
            type="number"
            step="0.1"
            min="0"
            max="1"
            {...form.register('model_config.dropout', { valueAsNumber: true })}
            defaultValue={form.watch('model_config.dropout') || 0.2}
            className="mt-1"
          />
          {form.formState.errors?.model_config?.dropout && (
            <p className="mt-1 text-sm text-destructive">
              {form.formState.errors.model_config.dropout.message as string}
            </p>
          )}
        </div>
      </div>

      <div>
        <Label htmlFor="output_type">
          Output Type <span className="text-destructive">*</span>
        </Label>
        <Select
          value={form.watch('model_config.output_type') || 'distribution'}
          onValueChange={(value) => form.setValue('model_config.output_type', value)}
        >
          <SelectTrigger className="mt-1">
            <SelectValue placeholder="Select output type" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="distribution">Distribution</SelectItem>
            <SelectItem value="classification">Classification</SelectItem>
          </SelectContent>
        </Select>
        {form.formState.errors?.model_config?.output_type && (
          <p className="mt-1 text-sm text-destructive">
            {form.formState.errors.model_config.output_type.message as string}
          </p>
        )}
      </div>
    </div>
  );
}
