'use client';

import React, { useMemo } from 'react';
import {
  LineChart,
  Line,
  Area,
  AreaChart,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Brush,
  ReferenceLine,
} from 'recharts';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import type { EquitySnapshot } from '@/types/backtest';

// Simple date formatter (replacing date-fns)
const formatDate = (dateString: string) => {
  const date = new Date(dateString);
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return `${months[date.getMonth()]} ${date.getDate()}, ${date.getFullYear()}`;
};

interface EquityCurveChartProps {
  equityCurve: EquitySnapshot[];
  initialCapital: number;
  className?: string;
}

interface ChartDataPoint {
  timestamp: string;
  date: string;
  equity: number;
  drawdown: number;
  return_pct: number;
}

export function EquityCurveChart({
  equityCurve,
  initialCapital,
  className,
}: EquityCurveChartProps) {
  const chartData = useMemo(() => {
    if (!equityCurve || equityCurve.length === 0) return [];

    let peak = initialCapital;
    const data: ChartDataPoint[] = equityCurve.map((snapshot) => {
      const equity = Number(snapshot.equity);
      if (equity > peak) peak = equity;
      const drawdown = ((peak - equity) / peak) * 100;
      const returnPct = ((equity - initialCapital) / initialCapital) * 100;

      return {
        timestamp: snapshot.timestamp,
        date: formatDate(snapshot.timestamp),
        equity,
        drawdown,
        return_pct: returnPct,
      };
    });

    return data;
  }, [equityCurve, initialCapital]);

  if (chartData.length === 0) {
    return (
      <Card className={className}>
        <CardHeader>
          <CardTitle>Equity Curve</CardTitle>
          <CardDescription>No data available</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-96 flex items-center justify-center text-muted-foreground">
            No equity data available
          </div>
        </CardContent>
      </Card>
    );
  }

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload as ChartDataPoint;
      return (
        <div className="bg-white p-4 border rounded-lg shadow-lg">
          <p className="font-semibold">{data.date}</p>
          <p className="text-sm text-gray-600">
            Equity: <span className="font-medium">${data.equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}</span>
          </p>
          <p className="text-sm text-gray-600">
            Return: <span className={cn('font-medium', data.return_pct >= 0 ? 'text-green-600' : 'text-red-600')}>
              {data.return_pct >= 0 ? '+' : ''}{data.return_pct.toFixed(2)}%
            </span>
          </p>
          <p className="text-sm text-gray-600">
            Drawdown: <span className="font-medium text-red-600">{data.drawdown.toFixed(2)}%</span>
          </p>
        </div>
      );
    }
    return null;
  };

  const maxEquity = Math.max(...chartData.map((d) => d.equity));
  const minEquity = Math.min(...chartData.map((d) => d.equity));
  const yAxisDomain = [
    minEquity * 0.98,
    maxEquity * 1.02,
  ];

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Equity Curve</CardTitle>
        <CardDescription>Portfolio value over time with drawdown overlay</CardDescription>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={400}>
          <AreaChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="colorEquity" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="colorDrawdown" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" className="stroke-gray-200" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 12 }}
              angle={-45}
              textAnchor="end"
              height={80}
            />
            <YAxis
              yAxisId="equity"
              domain={yAxisDomain}
              tick={{ fontSize: 12 }}
              tickFormatter={(value) => `$${(value / 1000).toFixed(0)}k`}
            />
            <Tooltip content={<CustomTooltip />} />
            <ReferenceLine
              yAxisId="equity"
              y={initialCapital}
              stroke="#6b7280"
              strokeDasharray="3 3"
              label={{ value: 'Initial Capital', position: 'insideTopRight' }}
            />
            {/* Equity Curve */}
            <Area
              yAxisId="equity"
              type="monotone"
              dataKey="equity"
              stroke="#3b82f6"
              strokeWidth={2}
              fillOpacity={1}
              fill="url(#colorEquity)"
              name="Equity"
            />
            {/* Drawdown Overlay (inverted) */}
            <Line
              yAxisId="equity"
              type="monotone"
              dataKey={(d: ChartDataPoint) => {
                const peak = Math.max(...chartData.slice(0, chartData.indexOf(d) + 1).map((p) => p.equity));
                return peak - (d.drawdown / 100) * peak;
              }}
              stroke="#ef4444"
              strokeWidth={1}
              strokeDasharray="2 2"
              dot={false}
              name="Drawdown"
            />
            <Brush
              dataKey="date"
              height={30}
              stroke="#8884d8"
              tickFormatter={(value) => {
                const date = new Date(value);
                const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
                return `${months[date.getMonth()]} ${date.getDate()}`;
              }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}

