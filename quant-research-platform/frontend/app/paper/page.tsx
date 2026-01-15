'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/lib/auth-context';
import { apiClient } from '@/lib/api-client';
import { Navbar } from '@/components/navigation/Navbar';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Plus, Calendar, Loader2, ExternalLink } from 'lucide-react';
import type { PaperSession } from '@/types/paper';

export default function PaperSessionsPage() {
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [sessions, setSessions] = useState<PaperSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated) {
      fetchSessions();
    }
  }, [isAuthenticated, authLoading, router]);

  const fetchSessions = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await apiClient.listPaperSessions();
      setSessions(data);
    } catch (err) {
      console.error('Failed to fetch paper sessions:', err);
      setError('Failed to load paper trading sessions. Please try again.');
    } finally {
      setLoading(false);
    }
  };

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

  if (!isAuthenticated) {
    return null;
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0 space-y-6">
          {/* Header */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Paper Trading Sessions</h1>
              <p className="mt-1 text-sm text-gray-500">
                Manage your paper trading sessions
              </p>
            </div>
            <Link href="/paper/new">
              <Button>
                <Plus className="h-4 w-4 mr-2" />
                New Session
              </Button>
            </Link>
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

          {/* Sessions Grid */}
          {sessions.length === 0 ? (
            <div className="text-center py-12 bg-white rounded-lg border border-gray-200">
              <p className="text-gray-500 mb-4">No paper trading sessions yet. Create your first one!</p>
              <Link href="/paper/new">
                <Button>
                  <Plus className="h-4 w-4 mr-2" />
                  New Session
                </Button>
              </Link>
            </div>
          ) : (
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              {sessions.map((session) => {
                const totalReturn = (session.current_equity - session.initial_capital) / session.initial_capital;
                return (
                  <Card key={session.id} className="hover:shadow-lg transition-shadow">
                    <CardHeader>
                      <div className="flex items-start justify-between">
                        <CardTitle className="text-lg">Session</CardTitle>
                        {getStatusBadge(session.status)}
                      </div>
                      <CardDescription>
                        Started: {new Date(session.started_at).toLocaleDateString()}
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-4">
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <div className="text-xs text-muted-foreground">Initial Capital</div>
                            <div className="text-lg font-semibold">
                              ${session.initial_capital.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                            </div>
                          </div>
                          <div>
                            <div className="text-xs text-muted-foreground">Current Equity</div>
                            <div className="text-lg font-semibold">
                              ${session.current_equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                            </div>
                          </div>
                        </div>
                        <div>
                          <div className="text-xs text-muted-foreground">Total Return</div>
                          <div
                            className={`text-xl font-bold ${
                              totalReturn >= 0 ? 'text-green-600' : 'text-red-600'
                            }`}
                          >
                            {(totalReturn * 100).toFixed(2)}%
                          </div>
                        </div>
                      </div>
                    </CardContent>
                    <CardContent className="pt-0">
                      <Link href={`/paper/${session.id}`}>
                        <Button variant="outline" className="w-full">
                          <ExternalLink className="h-4 w-4 mr-2" />
                          View Session
                        </Button>
                      </Link>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
