'use client';

import React from 'react';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { X, TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { PaperPosition } from '@/types/paper';

interface PositionsTableProps {
  positions: PaperPosition[];
  onClosePosition?: (symbol: string) => void;
  className?: string;
}

export function PositionsTable({
  positions,
  onClosePosition,
  className,
}: PositionsTableProps) {
  const formatCurrency = (value: number) => 
    `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

  const calculateMarketValue = (position: PaperPosition): number => {
    if (!position.current_price) return 0;
    return Math.abs(position.quantity) * position.current_price;
  };

  if (positions.length === 0) {
    return (
      <Card className={className}>
        <CardHeader>
          <CardTitle>Positions</CardTitle>
          <CardDescription>No open positions</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8 text-muted-foreground">
            No positions opened yet
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Open Positions</CardTitle>
        <CardDescription>{positions.length} position{positions.length !== 1 ? 's' : ''}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Symbol</TableHead>
                <TableHead className="text-right">Quantity</TableHead>
                <TableHead className="text-right">Avg Entry</TableHead>
                <TableHead className="text-right">Current Price</TableHead>
                <TableHead className="text-right">Market Value</TableHead>
                <TableHead className="text-right">Unrealized P&L</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {positions.map((position) => {
                const marketValue = calculateMarketValue(position);
                const isLong = position.quantity > 0;
                const pnl = position.unrealized_pnl || 0;
                const pnlPercent = position.avg_entry_price && position.current_price
                  ? ((position.current_price - position.avg_entry_price) / position.avg_entry_price) * 100
                  : 0;

                return (
                  <TableRow key={position.id}>
                    <TableCell>
                      <Badge variant="outline" className="font-mono">
                        {position.symbol}
                      </Badge>
                    </TableCell>
                    <TableCell className={cn('text-right font-mono', isLong ? 'text-green-600' : 'text-red-600')}>
                      {position.quantity.toLocaleString(undefined, { maximumFractionDigits: 6 })}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {formatCurrency(position.avg_entry_price)}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {position.current_price ? (
                        <div className="flex items-center justify-end gap-1">
                          {formatCurrency(position.current_price)}
                          {pnlPercent > 0 ? (
                            <TrendingUp className="h-3 w-3 text-green-600" />
                          ) : pnlPercent < 0 ? (
                            <TrendingDown className="h-3 w-3 text-red-600" />
                          ) : null}
                        </div>
                      ) : (
                        <span className="text-muted-foreground">-</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {marketValue > 0 ? formatCurrency(marketValue) : '-'}
                    </TableCell>
                    <TableCell
                      className={cn(
                        'text-right font-mono font-semibold',
                        pnl > 0 ? 'text-green-600' : pnl < 0 ? 'text-red-600' : 'text-gray-600'
                      )}
                    >
                      {pnl !== null && pnl !== undefined ? (
                        <div>
                          <div>{formatCurrency(pnl)}</div>
                          {position.avg_entry_price && position.current_price && (
                            <div className="text-xs text-muted-foreground">
                              ({pnlPercent >= 0 ? '+' : ''}{pnlPercent.toFixed(2)}%)
                            </div>
                          )}
                        </div>
                      ) : (
                        '-'
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      {onClosePosition && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => onClosePosition(position.symbol)}
                          className="text-destructive hover:text-destructive"
                        >
                          <X className="h-4 w-4 mr-1" />
                          Close
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>

        {/* Summary */}
        <div className="mt-4 pt-4 border-t">
          <div className="grid grid-cols-3 gap-4 text-sm">
            <div>
              <div className="text-muted-foreground">Total Market Value</div>
              <div className="text-lg font-semibold">
                {formatCurrency(
                  positions.reduce((sum, p) => sum + calculateMarketValue(p), 0)
                )}
              </div>
            </div>
            <div>
              <div className="text-muted-foreground">Total Unrealized P&L</div>
              <div
                className={cn(
                  'text-lg font-semibold',
                  positions.reduce((sum, p) => sum + (p.unrealized_pnl || 0), 0) > 0
                    ? 'text-green-600'
                    : positions.reduce((sum, p) => sum + (p.unrealized_pnl || 0), 0) < 0
                    ? 'text-red-600'
                    : ''
                )}
              >
                {formatCurrency(
                  positions.reduce((sum, p) => sum + (p.unrealized_pnl || 0), 0)
                )}
              </div>
            </div>
            <div>
              <div className="text-muted-foreground">Number of Positions</div>
              <div className="text-lg font-semibold">{positions.length}</div>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
