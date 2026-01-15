import React from 'react';
import { render, screen } from '@testing-library/react';
import { StrategyCard } from '@/components/strategy/StrategyCard';
import type { Strategy } from '@/types/strategy';

const mockStrategy: Strategy = {
  id: 'test-strategy-id',
  user_id: 'test-user-id',
  name: 'Test Strategy',
  description: 'Test strategy description',
  config: {
    symbols: ['AAPL'],
    timeframe: '1d',
    lookback_window: 64,
    feature_config: {},
    model_config: {},
    risk_map: {},
  },
  version: 1,
  created_at: '2023-01-01T00:00:00Z',
  updated_at: '2023-01-01T00:00:00Z',
};

describe('StrategyCard', () => {
  it('renders strategy name', () => {
    render(<StrategyCard strategy={mockStrategy} onView={() => {}} onEdit={() => {}} onDelete={() => {}} />);
    expect(screen.getByText('Test Strategy')).toBeInTheDocument();
  });

  it('renders strategy description', () => {
    render(<StrategyCard strategy={mockStrategy} onView={() => {}} onEdit={() => {}} onDelete={() => {}} />);
    expect(screen.getByText('Test strategy description')).toBeInTheDocument();
  });

  it('calls onView when view button is clicked', () => {
    const onView = jest.fn();
    render(<StrategyCard strategy={mockStrategy} onView={onView} onEdit={() => {}} onDelete={() => {}} />);
    const viewButton = screen.getByText(/view/i);
    viewButton.click();
    expect(onView).toHaveBeenCalledTimes(1);
  });

  it('calls onEdit when edit button is clicked', () => {
    const onEdit = jest.fn();
    render(<StrategyCard strategy={mockStrategy} onView={() => {}} onEdit={onEdit} onDelete={() => {}} />);
    const editButton = screen.getByText(/edit/i);
    editButton.click();
    expect(onEdit).toHaveBeenCalledTimes(1);
  });

  it('calls onDelete when delete button is clicked', () => {
    const onDelete = jest.fn();
    render(<StrategyCard strategy={mockStrategy} onView={() => {}} onEdit={() => {}} onDelete={onDelete} />);
    const deleteButton = screen.getByText(/delete/i);
    deleteButton.click();
    expect(onDelete).toHaveBeenCalledTimes(1);
  });
});
