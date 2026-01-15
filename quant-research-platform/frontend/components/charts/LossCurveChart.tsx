'use client';

import React from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

interface LossCurveChartProps {
  trainLoss?: number[];
  valLoss?: number[];
  bestEpoch?: number;
  className?: string;
}

export function LossCurveChart({
  trainLoss = [],
  valLoss = [],
  bestEpoch,
  className,
}: LossCurveChartProps) {
  // Combine train and val losses into chart data
  const chartData = React.useMemo(() => {
    const maxLength = Math.max(trainLoss.length, valLoss.length);
    const data = [];

    for (let i = 0; i < maxLength; i++) {
      data.push({
        epoch: i + 1,
        train_loss: trainLoss[i] !== undefined ? trainLoss[i] : null,
        val_loss: valLoss[i] !== undefined ? valLoss[i] : null,
      });
    }

    return data;
  }, [trainLoss, valLoss]);

  if (chartData.length === 0) {
    return (
      <Card className={className}>
        <CardHeader>
          <CardTitle>Training Loss Curve</CardTitle>
          <CardDescription>No training data available</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-96 flex items-center justify-center text-muted-foreground">
            No loss data available
          </div>
        </CardContent>
      </Card>
    );
  }

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      return (
        <div className="bg-white p-4 border rounded-lg shadow-lg">
          <p className="font-semibold mb-2">Epoch {data.epoch}</p>
          {data.train_loss !== null && (
            <p className="text-sm text-blue-600">
              Train Loss: <span className="font-medium">{data.train_loss.toFixed(6)}</span>
            </p>
          )}
          {data.val_loss !== null && (
            <p className="text-sm text-orange-600">
              Val Loss: <span className="font-medium">{data.val_loss.toFixed(6)}</span>
            </p>
          )}
        </div>
      );
    }
    return null;
  };

  // Find min and max values for Y-axis
  const allLosses = [...trainLoss, ...valLoss].filter((v) => v !== null && v !== undefined);
  const minLoss = Math.min(...allLosses);
  const maxLoss = Math.max(...allLosses);
  const yAxisDomain = [0, maxLoss * 1.1];

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Training Loss Curve</CardTitle>
        <CardDescription>
          Training and validation loss over epochs
          {bestEpoch !== undefined && ` (Best epoch: ${bestEpoch + 1})`}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={400}>
          <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-gray-200" />
            <XAxis
              dataKey="epoch"
              label={{ value: 'Epoch', position: 'insideBottom', offset: -5 }}
              tick={{ fontSize: 12 }}
            />
            <YAxis
              domain={yAxisDomain}
              label={{ value: 'Loss', angle: -90, position: 'insideLeft' }}
              tick={{ fontSize: 12 }}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend />
            {bestEpoch !== undefined && (
              <ReferenceLine
                x={bestEpoch + 1}
                stroke="#10b981"
                strokeDasharray="3 3"
                label={{ value: 'Best', position: 'top' }}
              />
            )}
            {trainLoss.length > 0 && (
              <Line
                type="monotone"
                dataKey="train_loss"
                stroke="#3b82f6"
                strokeWidth={2}
                dot={false}
                name="Train Loss"
                connectNulls
              />
            )}
            {valLoss.length > 0 && (
              <Line
                type="monotone"
                dataKey="val_loss"
                stroke="#f97316"
                strokeWidth={2}
                dot={false}
                name="Validation Loss"
                connectNulls
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
