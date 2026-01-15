'use client';

import React, { useEffect, useState } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';
import { apiClient } from '@/lib/api-client';
import { Navbar } from '@/components/navigation/Navbar';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { MetricsGrid } from '@/components/backtest/MetricsGrid';
import { EquityCurveChart } from '@/components/charts/EquityCurveChart';
import { TradeLogTable } from '@/components/backtest/TradeLogTable';
import { Loader2, Calendar, Clock, AlertCircle } from 'lucide-react';
import type { Backtest, Trade, EquitySnapshot } from '@/types/backtest';

const POLL_INTERVAL = 5000; // 5 seconds

export default function BacktestDetailPage() {
  const router = useRouter();
  const params = useParams();
  const backtestId = params.id as string;
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [backtest, setBacktest] = useState<Backtest | null>(null);
  const [trades, setTrades] = useState<Trade[]>([]);
  const [equityCurve, setEquityCurve] = useState<EquitySnapshot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [polling, setPolling] = useState(false);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated && backtestId) {
      fetchBacktest();
    }
  }, [isAuthenticated, authLoading, router, backtestId]);

  useEffect(() => {
    if (backtest && (backtest.status === 'running' || backtest.status === 'queued')) {
      setPolling(true);
      const interval = setInterval(() => {
        fetchBacktest();
      }, POLL_INTERVAL);

      return () => {
        clearInterval(interval);
        setPolling(false);
      };
    }
  }, [backtest?.status]);

  const fetchBacktest = async () => {
    try {
      setError(null);
      const backtestData = await apiClient.getBacktest(backtestId);
      setBacktest(backtestData);

      // If completed, fetch trades and equity curve
      if (backtestData.status === 'completed') {
        const [tradesData, equityData] = await Promise.all([
          apiClient.getBacktestTrades(backtestId).catch(() => []),
          apiClient.getBacktestEquity(backtestId).catch(() => []),
        ]);
        setTrades(tradesData);
        setEquityCurve(equityData);
      }
    } catch (err) {
      console.error('Failed to fetch backtest:', err);
      setError('Failed to load backtest. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const getStatusBadge = (status: string) => {
    const variants: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
      completed: 'default',
      running: 'secondary',
      queued: 'outline',
      error: 'destructive',
    };

    const colors: Record<string, string> = {
      completed: 'bg-green-500',
      running: 'bg-blue-500',
      queued: 'bg-yellow-500',
      error: 'bg-red-500',
    };

    return (
      <Badge variant={variants[status] || 'outline'} className={colors[status] || ''}>
        {status.charAt(0).toUpperCase() + status.slice(1)}
        {status === 'running' && polling && (
          <Loader2 className="h-3 w-3 ml-2 animate-spin" />
        )}
      </Badge>
    );
  };

  if (authLoading || loading) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
          <div className="px-4 py-6 sm:px-0">
            <div className="flex items-center justify-center h-64">
              <Loader2 className="h-8 w-8 animate-spin text-gray-400" />
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !backtest) {
    return null;
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0 space-y-6">
          {/* Header */}
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-3 mb-2">
                <h1 className="text-3xl font-bold text-gray-900">Backtest Results</h1>
                {getStatusBadge(backtest.status)}
              </div>
              <div className="flex items-center gap-6 text-sm text-muted-foreground">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4" />
                  <span>
                    {new Date(backtest.start_date).toLocaleDateString()} -{' '}
                    {new Date(backtest.end_date).toLocaleDateString()}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <Clock className="h-4 w-4" />
                  <span>
                    Created: {new Date(backtest.created_at).toLocaleString()}
                  </span>
                </div>
                {backtest.completed_at && (
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4" />
                    <span>
                      Completed: {new Date(backtest.completed_at).toLocaleString()}
                    </span>
                  </div>
                )}
              </div>
            </div>
            <Button variant="outline" onClick={() => router.push('/backtests')}>
              Back to Backtests
            </Button>
          </div>

          {error && (
            <div className="rounded-md bg-red-50 p-4">
              <div className="flex">
                <AlertCircle className="h-5 w-5 text-red-400" />
                <div className="ml-3">
                  <h3 className="text-sm font-medium text-red-800">{error}</h3>
                </div>
              </div>
            </div>
          )}

          {backtest.status === 'error' && backtest.error_message && (
            <Card className="border-red-200 bg-red-50">
              <CardHeader>
                <CardTitle className="text-red-800">Error</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-red-700">{backtest.error_message}</p>
              </CardContent>
            </Card>
          )}

          {/* Metrics Grid */}
          {backtest.status === 'completed' && backtest.metrics && (
            <MetricsGrid metrics={backtest.metrics} />
          )}

          {/* Content Tabs */}
          {backtest.status === 'completed' && (
            <Tabs defaultValue="overview" className="space-y-4">
              <TabsList>
                <TabsTrigger value="overview">Overview</TabsTrigger>
                <TabsTrigger value="trades">Trades ({trades.length})</TabsTrigger>
                <TabsTrigger value="metrics">Metrics</TabsTrigger>
              </TabsList>

              <TabsContent value="overview" className="space-y-4">
                {/* Equity Curve Chart */}
                <EquityCurveChart
                  equityCurve={equityCurve}
                  initialCapital={backtest.initial_capital}
                />

                {/* Summary Card */}
                <Card>
                  <CardHeader>
                    <CardTitle>Backtest Summary</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                      <div>
                        <div className="text-sm text-muted-foreground">Initial Capital</div>
                        <div className="text-xl font-semibold">
                          ${backtest.initial_capital.toLocaleString(undefined, {
                            minimumFractionDigits: 2,
                            maximumFractionDigits: 2,
                          })}
                        </div>
                      </div>
                      <div>
                        <div className="text-sm text-muted-foreground">Final Equity</div>
                        <div className="text-xl font-semibold">
                          {backtest.final_equity
                            ? `$${backtest.final_equity.toLocaleString(undefined, {
                                minimumFractionDigits: 2,
                                maximumFractionDigits: 2,
                              })}`
                            : '-'}
                        </div>
                      </div>
                      <div>
                        <div className="text-sm text-muted-foreground">Total Trades</div>
                        <div className="text-xl font-semibold">{trades.length}</div>
                      </div>
                      <div>
                        <div className="text-sm text-muted-foreground">Date Range</div>
                        <div className="text-sm font-semibold">
                          {new Date(backtest.start_date).toLocaleDateString('en-US', {
                            month: 'short',
                            year: 'numeric',
                          })}{' '}
                          -{' '}
                          {new Date(backtest.end_date).toLocaleDateString('en-US', {
                            month: 'short',
                            year: 'numeric',
                          })}
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="trades">
                <TradeLogTable trades={trades} />
              </TabsContent>

              <TabsContent value="metrics">
                <Card>
                  <CardHeader>
                    <CardTitle>Performance Metrics</CardTitle>
                    <CardDescription>Detailed performance analysis</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {backtest.metrics ? (
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        <div>
                          <div className="text-sm text-muted-foreground">Total Return</div>
                          <div className="text-2xl font-bold">
                            {(backtest.metrics.total_return * 100).toFixed(2)}%
                          </div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Annualized Return</div>
                          <div className="text-2xl font-bold">
                            {(backtest.metrics.annualized_return * 100).toFixed(2)}%
                          </div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Sharpe Ratio</div>
                          <div className="text-2xl font-bold">{backtest.metrics.sharpe_ratio.toFixed(2)}</div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Max Drawdown</div>
                          <div className="text-2xl font-bold text-red-600">
                            {(backtest.metrics.max_drawdown * 100).toFixed(2)}%
                          </div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Win Rate</div>
                          <div className="text-2xl font-bold">
                            {(backtest.metrics.win_rate * 100).toFixed(2)}%
                          </div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Profit Factor</div>
                          <div className="text-2xl font-bold">
                            {backtest.metrics.profit_factor
                              ? backtest.metrics.profit_factor.toFixed(2)
                              : 'N/A'}
                          </div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Winning Trades</div>
                          <div className="text-2xl font-bold text-green-600">
                            {backtest.metrics.num_wins}
                          </div>
                        </div>
                        <div>
                          <div className="text-sm text-muted-foreground">Losing Trades</div>
                          <div className="text-2xl font-bold text-red-600">
                            {backtest.metrics.num_losses}
                          </div>
                        </div>
                      </div>
                    ) : (
                      <div className="text-center py-8 text-muted-foreground">
                        No metrics available
                      </div>
                    )}
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>
          )}

          {/* Running/Queued State */}
          {(backtest.status === 'running' || backtest.status === 'queued') && (
            <Card>
              <CardContent className="py-12">
                <div className="text-center">
                  <Loader2 className="h-12 w-12 animate-spin text-primary mx-auto mb-4" />
                  <h3 className="text-lg font-semibold mb-2">Backtest {backtest.status}</h3>
                  <p className="text-muted-foreground">
                    Please wait while the backtest is being executed. This page will update automatically.
                  </p>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </main>
    </div>
  );
}
