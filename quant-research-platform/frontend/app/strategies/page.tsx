'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/lib/auth-context';
import { apiClient } from '@/lib/api-client';
import { Navbar } from '@/components/navigation/Navbar';
import { StrategyCard } from '@/components/strategy/StrategyCard';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Plus, Search, Loader2 } from 'lucide-react';
import type { Strategy } from '@/types/strategy';

export default function StrategiesPage() {
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [filteredStrategies, setFilteredStrategies] = useState<Strategy[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
      return;
    }

    if (isAuthenticated) {
      fetchStrategies();
    }
  }, [isAuthenticated, authLoading, router]);

  useEffect(() => {
    // Filter strategies based on search query
    if (searchQuery.trim() === '') {
      setFilteredStrategies(strategies);
    } else {
      const query = searchQuery.toLowerCase();
      const filtered = strategies.filter(
        (strategy) =>
          strategy.name.toLowerCase().includes(query) ||
          strategy.config.description?.toLowerCase().includes(query) ||
          strategy.config.symbols?.some((symbol) => symbol.toLowerCase().includes(query))
      );
      setFilteredStrategies(filtered);
    }
  }, [searchQuery, strategies]);

  const fetchStrategies = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await apiClient.listStrategies();
      setStrategies(data);
      setFilteredStrategies(data);
    } catch (err) {
      console.error('Failed to fetch strategies:', err);
      setError('Failed to load strategies. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteStrategy(id);
      // Remove from local state
      setStrategies(strategies.filter((s) => s.id !== id));
      setFilteredStrategies(filteredStrategies.filter((s) => s.id !== id));
    } catch (err) {
      console.error('Failed to delete strategy:', err);
      alert('Failed to delete strategy. Please try again.');
    }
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
              <h1 className="text-3xl font-bold text-gray-900">Strategies</h1>
              <p className="mt-1 text-sm text-gray-500">
                Create and manage your trading strategies
              </p>
            </div>
            <Link href="/strategies/new">
              <Button>
                <Plus className="h-4 w-4 mr-2" />
                New Strategy
              </Button>
            </Link>
          </div>

          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
            <Input
              type="text"
              placeholder="Search strategies by name, description, or symbol..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-10"
            />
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

          {/* Strategies Grid */}
          {filteredStrategies.length === 0 ? (
            <div className="text-center py-12 bg-white rounded-lg border border-gray-200">
              {searchQuery ? (
                <>
                  <p className="text-gray-500 mb-4">No strategies found matching your search.</p>
                  <Button variant="outline" onClick={() => setSearchQuery('')}>
                    Clear Search
                  </Button>
                </>
              ) : (
                <>
                  <p className="text-gray-500 mb-4">No strategies yet. Create your first one!</p>
                  <Link href="/strategies/new">
                    <Button>
                      <Plus className="h-4 w-4 mr-2" />
                      Create Strategy
                    </Button>
                  </Link>
                </>
              )}
            </div>
          ) : (
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              {filteredStrategies.map((strategy) => (
                <StrategyCard
                  key={strategy.id}
                  strategy={strategy}
                  onDelete={handleDelete}
                />
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
