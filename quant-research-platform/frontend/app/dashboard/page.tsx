'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/lib/auth-context';
import { apiClient } from '@/lib/api-client';
import { Navbar } from '@/components/navigation/Navbar';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { ActivityFeed, type ActivityItem } from '@/components/dashboard/ActivityFeed';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { 
  Strategy, 
  FileCode, 
  BarChart3, 
  Plus,
  Activity,
  TrendingUp,
} from 'lucide-react';
import type { Strategy as StrategyType, Model, Backtest } from '@/types';

interface DashboardStats {
  totalStrategies: number;
  totalModels: number;
  totalBacktests: number;
  activeBacktests: number;
}

export default function DashboardPage() {
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState<DashboardStats>({
    totalStrategies: 0,
    totalModels: 0,
    totalBacktests: 0,
    activeBacktests: 0,
  });
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated) {
      fetchDashboardData();
    }
  }, [isAuthenticated, authLoading, router]);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch all data in parallel
      const [strategies, models, backtests] = await Promise.all([
        apiClient.listStrategies().catch(() => []),
        apiClient.listModels().catch(() => []),
        apiClient.listBacktests().catch(() => []),
      ]);

      // Calculate stats
      const totalStrategies = strategies.length;
      const totalModels = models.length;
      const totalBacktests = backtests.length;
      const activeBacktests = backtests.filter(
        (bt) => bt.status === 'running' || bt.status === 'queued'
      ).length;

      setStats({
        totalStrategies,
        totalModels,
        totalBacktests,
        activeBacktests,
      });

      // Generate activity feed from recent items
      const recentActivities: ActivityItem[] = [];

      // Add recent strategies
      strategies
        .slice(0, 3)
        .forEach((strategy: StrategyType) => {
          recentActivities.push({
            id: `strategy-${strategy.id}`,
            type: 'strategy',
            action: 'Strategy created',
            description: strategy.name,
            timestamp: strategy.created_at,
            status: 'success',
          });
        });

      // Add recent models
      models
        .slice(0, 3)
        .forEach((model: Model) => {
          recentActivities.push({
            id: `model-${model.id}`,
            type: 'model',
            action: `Model ${model.status === 'trained' ? 'trained' : 'training'}`,
            description: `Version ${model.version} - ${model.status}`,
            timestamp: model.created_at,
            status: model.status === 'trained' ? 'success' : model.status === 'failed' ? 'error' : 'running',
          });
        });

      // Add recent backtests
      backtests
        .slice(0, 3)
        .forEach((backtest: Backtest) => {
          recentActivities.push({
            id: `backtest-${backtest.id}`,
            type: 'backtest',
            action: `Backtest ${backtest.status}`,
            description: `Started ${new Date(backtest.start_date).toLocaleDateString()}`,
            timestamp: backtest.created_at,
            status: backtest.status === 'completed' ? 'success' : 
                    backtest.status === 'error' ? 'error' : 
                    backtest.status === 'running' ? 'running' : 'pending',
          });
        });

      // Sort by timestamp (most recent first) and limit to 10
      recentActivities.sort((a, b) => 
        new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
      );
      setActivities(recentActivities.slice(0, 10));

    } catch (err) {
      console.error('Failed to fetch dashboard data:', err);
      setError('Failed to load dashboard data. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  if (authLoading || loading) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
          <div className="px-4 py-6 sm:px-0">
            <div className="flex items-center justify-center h-64">
              <div className="text-gray-500">Loading dashboard...</div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0 space-y-6">
          {/* Header */}
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
              <p className="mt-1 text-sm text-gray-500">
                Overview of your strategies, models, and backtests
              </p>
            </div>
            <div className="flex space-x-3">
              <Link href="/strategies/new">
                <Button>
                  <Plus className="h-4 w-4 mr-2" />
                  New Strategy
                </Button>
              </Link>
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
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="Total Strategies"
              value={stats.totalStrategies}
              icon={<Strategy className="h-4 w-4" />}
            />
            <MetricCard
              title="Trained Models"
              value={stats.totalModels}
              icon={<FileCode className="h-4 w-4" />}
            />
            <MetricCard
              title="Total Backtests"
              value={stats.totalBacktests}
              icon={<BarChart3 className="h-4 w-4" />}
            />
            <MetricCard
              title="Active Backtests"
              value={stats.activeBacktests}
              icon={<Activity className="h-4 w-4" />}
              change={stats.totalBacktests > 0 
                ? ((stats.activeBacktests / stats.totalBacktests) * 100) 
                : null}
              changeLabel="of total"
            />
          </div>

          {/* Quick Actions */}
          <Card>
            <CardHeader>
              <CardTitle>Quick Actions</CardTitle>
              <CardDescription>
                Common tasks to get started
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 md:grid-cols-3">
                <Link href="/strategies/new">
                  <Button variant="outline" className="w-full justify-start">
                    <Plus className="mr-2 h-4 w-4" />
                    Create Strategy
                  </Button>
                </Link>
                <Link href="/models">
                  <Button variant="outline" className="w-full justify-start">
                    <TrendingUp className="mr-2 h-4 w-4" />
                    Train Model
                  </Button>
                </Link>
                <Link href="/backtests/new">
                  <Button variant="outline" className="w-full justify-start">
                    <BarChart3 className="mr-2 h-4 w-4" />
                    Run Backtest
                  </Button>
                </Link>
              </div>
            </CardContent>
          </Card>

          {/* Activity Feed */}
          <div className="grid gap-6 md:grid-cols-2">
            <ActivityFeed activities={activities} className="md:col-span-2" />
          </div>
        </div>
      </main>
    </div>
  );
}
