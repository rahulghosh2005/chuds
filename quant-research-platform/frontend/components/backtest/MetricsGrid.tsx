import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { TrendingUp, TrendingDown, DollarSign, BarChart3, AlertTriangle, Target, Activity } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { BacktestMetrics } from '@/types/backtest';

interface MetricsGridProps {
  metrics: BacktestMetrics | null;
  className?: string;
}

export function MetricsGrid({ metrics, className }: MetricsGridProps) {
  if (!metrics) {
    return (
      <div className={cn('grid grid-cols-2 md:grid-cols-4 gap-4', className)}>
        {Array.from({ length: 8 }).map((_, i) => (
          <Card key={i} className="animate-pulse">
            <CardHeader className="pb-2">
              <div className="h-4 bg-gray-200 rounded w-3/4" />
            </CardHeader>
            <CardContent>
              <div className="h-8 bg-gray-200 rounded w-1/2" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  const formatPercent = (value: number) => `${(value * 100).toFixed(2)}%`;
  const formatCurrency = (value: number) => `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

  const metricCards = [
    {
      title: 'Total Return',
      value: formatPercent(metrics.total_return),
      change: metrics.total_return >= 0,
      icon: DollarSign,
      color: metrics.total_return >= 0 ? 'text-green-600' : 'text-red-600',
    },
    {
      title: 'Annualized Return',
      value: formatPercent(metrics.annualized_return),
      change: metrics.annualized_return >= 0,
      icon: TrendingUp,
      color: metrics.annualized_return >= 0 ? 'text-green-600' : 'text-red-600',
    },
    {
      title: 'Sharpe Ratio',
      value: metrics.sharpe_ratio.toFixed(2),
      change: metrics.sharpe_ratio >= 1,
      icon: BarChart3,
      color: metrics.sharpe_ratio >= 1 ? 'text-green-600' : metrics.sharpe_ratio >= 0 ? 'text-yellow-600' : 'text-red-600',
    },
    {
      title: 'Max Drawdown',
      value: formatPercent(metrics.max_drawdown),
      change: false,
      icon: AlertTriangle,
      color: 'text-red-600',
    },
    {
      title: 'Win Rate',
      value: formatPercent(metrics.win_rate),
      change: metrics.win_rate >= 0.5,
      icon: Target,
      color: metrics.win_rate >= 0.5 ? 'text-green-600' : 'text-red-600',
    },
    {
      title: 'Profit Factor',
      value: metrics.profit_factor ? metrics.profit_factor.toFixed(2) : 'N/A',
      change: metrics.profit_factor ? metrics.profit_factor >= 1 : null,
      icon: Activity,
      color: metrics.profit_factor ? (metrics.profit_factor >= 1 ? 'text-green-600' : 'text-red-600') : 'text-gray-600',
    },
    {
      title: 'Total Trades',
      value: metrics.num_trades.toString(),
      change: null,
      icon: Activity,
      color: 'text-gray-900',
    },
    {
      title: 'Wins / Losses',
      value: `${metrics.num_wins} / ${metrics.num_losses}`,
      change: metrics.num_wins > metrics.num_losses,
      icon: BarChart3,
      color: metrics.num_wins > metrics.num_losses ? 'text-green-600' : 'text-red-600',
    },
  ];

  return (
    <div className={cn('grid grid-cols-2 md:grid-cols-4 gap-4', className)}>
      {metricCards.map((metric, index) => {
        const Icon = metric.icon;
        return (
          <Card key={index} className={cn('border-l-4', metric.change === true ? 'border-l-green-500' : metric.change === false ? 'border-l-red-500' : 'border-l-gray-300')}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  {metric.title}
                </CardTitle>
                <Icon className={cn('h-4 w-4', metric.color)} />
              </div>
            </CardHeader>
            <CardContent>
              <div className={cn('text-2xl font-bold', metric.color)}>
                {metric.value}
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
