'use client';

import React, { useState, useMemo } from 'react';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Download, ChevronLeft, ChevronRight, ArrowUpDown } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Trade } from '@/types/backtest';

interface TradeLogTableProps {
  trades: Trade[];
  className?: string;
}

type SortField = 'timestamp' | 'symbol' | 'side' | 'quantity' | 'price' | 'pnl';
type SortDirection = 'asc' | 'desc';

export function TradeLogTable({ trades, className }: TradeLogTableProps) {
  const [searchSymbol, setSearchSymbol] = useState('');
  const [sortField, setSortField] = useState<SortField>('timestamp');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 50;

  // Get unique symbols for filter
  const symbols = useMemo(() => {
    const unique = Array.from(new Set(trades.map((t) => t.symbol))).sort();
    return unique;
  }, [trades]);

  // Filter and sort trades
  const processedTrades = useMemo(() => {
    let filtered = trades;

    // Filter by symbol
    if (searchSymbol) {
      filtered = filtered.filter((t) =>
        t.symbol.toLowerCase().includes(searchSymbol.toLowerCase())
      );
    }

    // Sort
    const sorted = [...filtered].sort((a, b) => {
      let aValue: any = a[sortField];
      let bValue: any = b[sortField];

      // Handle numeric values
      if (sortField === 'quantity' || sortField === 'price' || sortField === 'pnl') {
        aValue = aValue ?? 0;
        bValue = bValue ?? 0;
      }

      // Handle dates
      if (sortField === 'timestamp') {
        aValue = new Date(aValue).getTime();
        bValue = new Date(bValue).getTime();
      }

      if (sortDirection === 'asc') {
        return aValue > bValue ? 1 : -1;
      } else {
        return aValue < bValue ? 1 : -1;
      }
    });

    return sorted;
  }, [trades, searchSymbol, sortField, sortDirection]);

  // Pagination
  const totalPages = Math.ceil(processedTrades.length / itemsPerPage);
  const startIndex = (currentPage - 1) * itemsPerPage;
  const endIndex = startIndex + itemsPerPage;
  const paginatedTrades = processedTrades.slice(startIndex, endIndex);

  const handleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDirection(sortDirection === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection('desc');
    }
    setCurrentPage(1);
  };

  const exportCSV = () => {
    const headers = ['Timestamp', 'Symbol', 'Side', 'Quantity', 'Price', 'P&L', 'Commission', 'Slippage'];
    const rows = processedTrades.map((trade) => [
      new Date(trade.timestamp).toISOString(),
      trade.symbol,
      trade.side,
      trade.quantity.toString(),
      trade.price.toString(),
      trade.pnl?.toString() || '0',
      trade.commission.toString(),
      trade.slippage.toString(),
    ]);

    const csvContent = [
      headers.join(','),
      ...rows.map((row) => row.join(',')),
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `trades_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const formatCurrency = (value: number) => `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <Card className={className}>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Trade Log</CardTitle>
            <CardDescription>
              {processedTrades.length} trades {searchSymbol && `matching "${searchSymbol}"`}
            </CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={exportCSV}>
            <Download className="h-4 w-4 mr-2" />
            Export CSV
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {/* Filters */}
        <div className="mb-4 flex gap-4">
          <div className="flex-1">
            <Input
              placeholder="Filter by symbol..."
              value={searchSymbol}
              onChange={(e) => {
                setSearchSymbol(e.target.value);
                setCurrentPage(1);
              }}
            />
          </div>
          <Select
            value={searchSymbol || 'all'}
            onValueChange={(value) => {
              setSearchSymbol(value === 'all' ? '' : value);
              setCurrentPage(1);
            }}
          >
            <SelectTrigger className="w-[180px]">
              <SelectValue placeholder="All symbols" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All symbols</SelectItem>
              {symbols.map((symbol) => (
                <SelectItem key={symbol} value={symbol}>
                  {symbol}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Table */}
        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="cursor-pointer" onClick={() => handleSort('timestamp')}>
                  <div className="flex items-center gap-2">
                    Timestamp
                    <ArrowUpDown className="h-3 w-3" />
                  </div>
                </TableHead>
                <TableHead className="cursor-pointer" onClick={() => handleSort('symbol')}>
                  <div className="flex items-center gap-2">
                    Symbol
                    <ArrowUpDown className="h-3 w-3" />
                  </div>
                </TableHead>
                <TableHead className="cursor-pointer" onClick={() => handleSort('side')}>
                  <div className="flex items-center gap-2">
                    Side
                    <ArrowUpDown className="h-3 w-3" />
                  </div>
                </TableHead>
                <TableHead className="cursor-pointer text-right" onClick={() => handleSort('quantity')}>
                  <div className="flex items-center justify-end gap-2">
                    Quantity
                    <ArrowUpDown className="h-3 w-3" />
                  </div>
                </TableHead>
                <TableHead className="cursor-pointer text-right" onClick={() => handleSort('price')}>
                  <div className="flex items-center justify-end gap-2">
                    Price
                    <ArrowUpDown className="h-3 w-3" />
                  </div>
                </TableHead>
                <TableHead className="cursor-pointer text-right" onClick={() => handleSort('pnl')}>
                  <div className="flex items-center justify-end gap-2">
                    P&L
                    <ArrowUpDown className="h-3 w-3" />
                  </div>
                </TableHead>
                <TableHead className="text-right">Commission</TableHead>
                <TableHead className="text-right">Slippage</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {paginatedTrades.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={8} className="text-center py-8 text-muted-foreground">
                    No trades found
                  </TableCell>
                </TableRow>
              ) : (
                paginatedTrades.map((trade) => (
                  <TableRow key={trade.id}>
                    <TableCell className="font-mono text-xs">
                      {formatDate(trade.timestamp)}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">{trade.symbol}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={trade.side === 'buy' ? 'default' : 'secondary'}
                        className={trade.side === 'buy' ? 'bg-green-500' : 'bg-red-500'}
                      >
                        {trade.side.toUpperCase()}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {trade.quantity.toLocaleString(undefined, { maximumFractionDigits: 6 })}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {formatCurrency(trade.price)}
                    </TableCell>
                    <TableCell
                      className={cn(
                        'text-right font-mono font-semibold',
                        trade.pnl && trade.pnl > 0
                          ? 'text-green-600'
                          : trade.pnl && trade.pnl < 0
                          ? 'text-red-600'
                          : 'text-gray-600'
                      )}
                    >
                      {trade.pnl !== null && trade.pnl !== undefined
                        ? formatCurrency(trade.pnl)
                        : '-'}
                    </TableCell>
                    <TableCell className="text-right font-mono text-sm text-muted-foreground">
                      {formatCurrency(trade.commission)}
                    </TableCell>
                    <TableCell className="text-right font-mono text-sm text-muted-foreground">
                      {formatCurrency(trade.slippage)}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between mt-4">
            <div className="text-sm text-muted-foreground">
              Showing {startIndex + 1} to {Math.min(endIndex, processedTrades.length)} of{' '}
              {processedTrades.length} trades
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={currentPage === 1}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Button>
              <div className="flex items-center gap-2">
                <span className="text-sm">
                  Page {currentPage} of {totalPages}
                </span>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={currentPage === totalPages}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
