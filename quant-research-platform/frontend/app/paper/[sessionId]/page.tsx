'use client';

import React, { useEffect, useState } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';
import { apiClient } from '@/lib/api-client';
import { useRealtime } from '@/lib/hooks/useRealtime';
import { Navbar } from '@/components/navigation/Navbar';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { PositionsTable } from '@/components/paper/PositionsTable';
import { OrdersTable } from '@/components/paper/OrdersTable';
import { EquityCurveChart } from '@/components/charts/EquityCurveChart';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { Loader2, Play, Pause, Square, Calendar, DollarSign, TrendingUp, AlertTriangle, Activity, BarChart3 } from 'lucide-react';
import type { PaperSession, PaperOrder, PaperPosition } from '@/types/paper';

const REFRESH_INTERVAL = 5000; // 5 seconds

export default function PaperSessionPage() {
  const router = useRouter();
  const params = useParams();
  const sessionId = params.sessionId as string;
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [session, setSession] = useState<PaperSession | null>(null);
  const [positions, setPositions] = useState<PaperPosition[]>([]);
  const [orders, setOrders] = useState<PaperOrder[]>([]);
  const [equityHistory, setEquityHistory] = useState<Array<{ timestamp: string; equity: number; positions: Record<string, number> }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const fetchSessionData = React.useCallback(async () => {
    try {
      setError(null);
      const sessionData = await apiClient.getPaperSession(sessionId);
      setSession(sessionData);
    } catch (err) {
      console.error('Failed to fetch session:', err);
      setError('Failed to load paper trading session. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  const fetchRelatedData = React.useCallback(async () => {
    if (!session || !sessionId) return;
    
    try {
      const [positionsData, ordersData] = await Promise.all([
        apiClient.getPaperPositions(sessionId).catch(() => []),
        apiClient.getPaperOrders(sessionId).catch(() => []),
      ]);
      setPositions(positionsData);
      setOrders(ordersData);

      // Build equity history from positions and orders (placeholder - would come from backend)
      // For now, we'll use current_equity and timestamps
      const history: Array<{ timestamp: string; equity: number; positions: Record<string, number> }> = [
        {
          timestamp: session.started_at,
          equity: session.initial_capital,
          positions: {},
        },
        {
          timestamp: new Date().toISOString(),
          equity: session.current_equity,
          positions: positionsData.reduce(
            (acc, p) => ({ ...acc, [p.symbol]: p.quantity }),
            {}
          ),
        },
      ];
      setEquityHistory(history);
    } catch (err) {
      console.error('Failed to fetch related data:', err);
    }
  }, [session, sessionId]);

  // Real-time updates using polling (can be replaced with WebSocket)
  const enabled = session?.status === 'active';
  const { data: sessionData } = useRealtime(
    () => apiClient.getPaperSession(sessionId),
    REFRESH_INTERVAL,
    enabled
  );

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated && sessionId) {
      fetchSessionData();
    }
  }, [isAuthenticated, authLoading, router, sessionId, fetchSessionData]);

  useEffect(() => {
    if (sessionData) {
      setSession(sessionData);
    }
  }, [sessionData]);

  useEffect(() => {
    fetchRelatedData();
  }, [fetchRelatedData]);

  const handleStatusChange = async (status: 'active' | 'paused' | 'stopped') => {
    try {
      setActionLoading(status);
      const updated = await apiClient.updatePaperSessionStatus(sessionId, status);
      setSession(updated);
    } catch (err) {
      console.error('Failed to update status:', err);
      alert(`Failed to ${status} session. Please try again.`);
    } finally {
      setActionLoading(null);
    }
  };

  const handleClosePosition = async (symbol: string) => {
    if (!window.confirm(`Are you sure you want to close position in ${symbol}?`)) {
      return;
    }

    try {
      await apiClient.closePaperPosition(sessionId, symbol);
      fetchRelatedData();
    } catch (err) {
      console.error('Failed to close position:', err);
      alert('Failed to close position. Please try again.');
    }
  };

  const handleCancelOrder = async (orderId: string) => {
    if (!window.confirm('Are you sure you want to cancel this order?')) {
      return;
    }

    try {
      await apiClient.cancelPaperOrder(sessionId, orderId);
      fetchRelatedData();
    } catch (err) {
      console.error('Failed to cancel order:', err);
      alert('Failed to cancel order. Please try again.');
    }
  };

  // Calculate metrics
  const totalReturn = session
    ? (session.current_equity - session.initial_capital) / session.initial_capital
    : 0;
  
  const todayPnL = 0; // Placeholder - would calculate from today's trades
  const sharpeRatio = 0; // Placeholder - would calculate from returns
  const maxDrawdown = 0; // Placeholder - would calculate from equity history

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

  if (!isAuthenticated || !session) {
    return null;
  }

  const getStatusBadge = (status: string) => {
    const variants: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
      active: 'default',
      paused: 'secondary',
      stopped: 'destructive',
    };

    const colors: Record<string, string> = {
      active: 'bg-green-500',
      paused: 'bg-yellow-500',
      stopped: 'bg-red-500',
    };

    return (
      <Badge variant={variants[status] || 'outline'} className={colors[status] || ''}>
        {status.charAt(0).toUpperCase() + status.slice(1)}
        {status === 'active' && enabled && (
          <Loader2 className="h-3 w-3 ml-2 animate-spin" />
        )}
      </Badge>
    );
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0 space-y-6">
          {/* Header */}
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-3 mb-2">
                <h1 className="text-3xl font-bold text-gray-900">Paper Trading Session</h1>
                {getStatusBadge(session.status)}
              </div>
              <div className="flex items-center gap-6 text-sm text-muted-foreground">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4" />
                  <span>Started: {new Date(session.started_at).toLocaleString()}</span>
                </div>
                {session.stopped_at && (
                  <div className="flex items-center gap-2">
                    <Calendar className="h-4 w-4" />
                    <span>Stopped: {new Date(session.stopped_at).toLocaleString()}</span>
                  </div>
                )}
              </div>
            </div>
            <div className="flex gap-2">
              {session.status === 'active' && (
                <>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleStatusChange('paused')}
                    disabled={actionLoading !== null}
                  >
                    <Pause className="h-4 w-4 mr-2" />
                    {actionLoading === 'paused' ? 'Pausing...' : 'Pause'}
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => handleStatusChange('stopped')}
                    disabled={actionLoading !== null}
                  >
                    <Square className="h-4 w-4 mr-2" />
                    {actionLoading === 'stopped' ? 'Stopping...' : 'Stop'}
                  </Button>
                </>
              )}
              {session.status === 'paused' && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleStatusChange('active')}
                  disabled={actionLoading !== null}
                >
                  <Play className="h-4 w-4 mr-2" />
                  {actionLoading === 'active' ? 'Resuming...' : 'Resume'}
                </Button>
              )}
              <Button variant="outline" onClick={() => router.push('/paper')}>
                Back to Sessions
              </Button>
            </div>
          </div>

          {error && (
            <div className="rounded-md bg-red-50 p-4">
              <div className="flex">
                <div className="ml-3">
                  <h3 className="text-sm font-medium text-red-800">{error}</h3>
                </div>
              </div>
            </div>
          )}

          {/* Metric Cards */}
          <div className="grid gap-4 md:grid-cols-5">
            <MetricCard
              title="Current Equity"
              value={`$${session.current_equity.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
              icon={<DollarSign className="h-4 w-4" />}
            />
            <MetricCard
              title="Today's P&L"
              value={`$${todayPnL.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
              change={todayPnL >= 0 ? 0 : -1}
              icon={<TrendingUp className="h-4 w-4" />}
            />
            <MetricCard
              title="Total Return"
              value={`${(totalReturn * 100).toFixed(2)}%`}
              change={totalReturn >= 0 ? 0 : -1}
              icon={<BarChart3 className="h-4 w-4" />}
            />
            <MetricCard
              title="Sharpe Ratio"
              value={sharpeRatio.toFixed(2)}
              icon={<Activity className="h-4 w-4" />}
            />
            <MetricCard
              title="Max Drawdown"
              value={`${(maxDrawdown * 100).toFixed(2)}%`}
              icon={<AlertTriangle className="h-4 w-4" />}
            />
          </div>

          {/* Content Tabs */}
          <Tabs defaultValue="positions" className="space-y-4">
            <TabsList>
              <TabsTrigger value="positions">
                Positions ({positions.length})
              </TabsTrigger>
              <TabsTrigger value="orders">
                Orders ({orders.length})
              </TabsTrigger>
              <TabsTrigger value="equity">Equity Chart</TabsTrigger>
              <TabsTrigger value="metrics">Metrics History</TabsTrigger>
            </TabsList>

            <TabsContent value="positions">
              <PositionsTable
                positions={positions}
                onClosePosition={session.status === 'active' ? handleClosePosition : undefined}
              />
            </TabsContent>

            <TabsContent value="orders">
              <OrdersTable
                orders={orders}
                onCancel={session.status === 'active' ? handleCancelOrder : undefined}
              />
            </TabsContent>

            <TabsContent value="equity">
              <EquityCurveChart
                equityCurve={equityHistory.map((h) => ({
                  id: 0,
                  timestamp: h.timestamp,
                  equity: h.equity,
                  positions: h.positions,
                }))}
                initialCapital={session.initial_capital}
              />
            </TabsContent>

            <TabsContent value="metrics">
              <Card>
                <CardHeader>
                  <CardTitle>Performance Metrics History</CardTitle>
                  <CardDescription>
                    Historical performance metrics over time
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="text-center py-8 text-muted-foreground">
                    Metrics history will be displayed here once backend is implemented
                  </div>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </main>
    </div>
  );
}
