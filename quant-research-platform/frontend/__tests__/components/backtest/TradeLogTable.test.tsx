import React from 'react';
import { render, screen } from '@testing-library/react';
import { TradeLogTable } from '@/components/backtest/TradeLogTable';
import type { Trade } from '@/types/backtest';

const mockTrades: Trade[] = [
  {
    id: 1,
    symbol: 'AAPL',
    timestamp: '2023-01-01T00:00:00Z',
    side: 'buy',
    quantity: 100,
    price: 150,
    commission: 1,
    slippage: 0.5,
    pnl: null,
    position_before: 0,
    position_after: 100,
  },
  {
    id: 2,
    symbol: 'AAPL',
    timestamp: '2023-01-02T00:00:00Z',
    side: 'sell',
    quantity: 100,
    price: 155,
    commission: 1,
    slippage: 0.5,
    pnl: 500,
    position_before: 100,
    position_after: 0,
  },
];

describe('TradeLogTable', () => {
  it('renders trades table', () => {
    render(<TradeLogTable trades={mockTrades} />);
    expect(screen.getByText('AAPL')).toBeInTheDocument();
    expect(screen.getByText(/buy/i)).toBeInTheDocument();
    expect(screen.getByText(/sell/i)).toBeInTheDocument();
  });

  it('displays trade details correctly', () => {
    render(<TradeLogTable trades={mockTrades} />);
    expect(screen.getByText('100')).toBeInTheDocument();
    expect(screen.getByText('150')).toBeInTheDocument();
    expect(screen.getByText('155')).toBeInTheDocument();
  });

  it('shows empty state when no trades', () => {
    render(<TradeLogTable trades={[]} />);
    expect(screen.getByText(/no trades/i)).toBeInTheDocument();
  });
});
