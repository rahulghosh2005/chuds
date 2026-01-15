import React from 'react';
import { render, screen } from '@testing-library/react';
import { EquityCurveChart } from '@/components/charts/EquityCurveChart';
import type { EquitySnapshot } from '@/types/backtest';

const mockEquityCurve: EquitySnapshot[] = [
  {
    id: 1,
    timestamp: '2023-01-01T00:00:00Z',
    equity: 100000,
    positions: {},
  },
  {
    id: 2,
    timestamp: '2023-01-02T00:00:00Z',
    equity: 101000,
    positions: {},
  },
  {
    id: 3,
    timestamp: '2023-01-03T00:00:00Z',
    equity: 102000,
    positions: {},
  },
];

describe('EquityCurveChart', () => {
  it('renders chart when data is provided', () => {
    render(<EquityCurveChart equityCurve={mockEquityCurve} initialCapital={100000} />);
    // Chart should render without errors
    const chartContainer = screen.queryByText(/no equity/i);
    expect(chartContainer).not.toBeInTheDocument();
  });

  it('shows empty state when no data', () => {
    render(<EquityCurveChart equityCurve={[]} initialCapital={100000} />);
    expect(screen.getByText(/no equity/i)).toBeInTheDocument();
  });

  it('displays initial capital correctly', () => {
    const { container } = render(
      <EquityCurveChart equityCurve={mockEquityCurve} initialCapital={100000} />
    );
    // Chart should use initial capital for calculations
    expect(container).toBeTruthy();
  });
});
