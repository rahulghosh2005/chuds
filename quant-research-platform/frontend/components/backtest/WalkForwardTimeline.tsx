'use client';

import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

interface Window {
  train_start: string;
  train_end: string;
  test_start: string;
  test_end: string;
  window_number: number;
}

interface WalkForwardTimelineProps {
  windows: Window[];
  className?: string;
}

export function WalkForwardTimeline({ windows, className }: WalkForwardTimelineProps) {
  if (!windows || windows.length === 0) {
    return (
      <Card className={className}>
        <CardHeader>
          <CardTitle>Walk-Forward Timeline</CardTitle>
          <CardDescription>No walk-forward windows available</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-64 flex items-center justify-center text-muted-foreground">
            No timeline data available
          </div>
        </CardContent>
      </Card>
    );
  }

  // Get overall date range
  const allDates = windows.flatMap((w) => [
    new Date(w.train_start),
    new Date(w.train_end),
    new Date(w.test_start),
    new Date(w.test_end),
  ]);
  const minDate = new Date(Math.min(...allDates.map((d) => d.getTime())));
  const maxDate = new Date(Math.max(...allDates.map((d) => d.getTime())));

  const totalDays = (maxDate.getTime() - minDate.getTime()) / (1000 * 60 * 60 * 24);

  // SVG dimensions
  const height = 40 + windows.length * 80;
  const width = 800;
  const margin = { top: 20, right: 200, left: 150, bottom: 20 };
  const chartWidth = width - margin.left - margin.right;

  // Date to X position converter
  const dateToX = (date: Date) => {
    const daysFromStart = (date.getTime() - minDate.getTime()) / (1000 * 60 * 60 * 24);
    return margin.left + (daysFromStart / totalDays) * chartWidth;
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  };

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Walk-Forward Timeline</CardTitle>
        <CardDescription>
          Visualization of training and testing windows
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <svg width={width} height={height} className="border rounded">
            {/* Y-axis labels and lines for each window */}
            {windows.map((window, index) => {
              const y = 60 + index * 80;
              const trainX1 = dateToX(new Date(window.train_start));
              const trainX2 = dateToX(new Date(window.train_end));
              const testX1 = dateToX(new Date(window.test_start));
              const testX2 = dateToX(new Date(window.test_end));

              return (
                <g key={window.window_number}>
                  {/* Window number label */}
                  <text
                    x={margin.left - 20}
                    y={y + 10}
                    textAnchor="end"
                    fontSize="14"
                    fontWeight="semibold"
                    fill="#374151"
                  >
                    Window {window.window_number}
                  </text>

                  {/* Horizontal line */}
                  <line
                    x1={margin.left}
                    y1={y}
                    x2={margin.left + chartWidth}
                    y2={y}
                    stroke="#e5e7eb"
                    strokeWidth={1}
                  />

                  {/* Train window */}
                  <rect
                    x={trainX1}
                    y={y - 15}
                    width={trainX2 - trainX1}
                    height={30}
                    fill="#3b82f6"
                    opacity={0.7}
                    rx={4}
                  />
                  <text
                    x={trainX1 + (trainX2 - trainX1) / 2}
                    y={y + 4}
                    textAnchor="middle"
                    fontSize="11"
                    fill="white"
                    fontWeight="medium"
                  >
                    Train
                  </text>

                  {/* Test window */}
                  <rect
                    x={testX1}
                    y={y - 15}
                    width={testX2 - testX1}
                    height={30}
                    fill="#10b981"
                    opacity={0.7}
                    rx={4}
                  />
                  <text
                    x={testX1 + (testX2 - testX1) / 2}
                    y={y + 4}
                    textAnchor="middle"
                    fontSize="11"
                    fill="white"
                    fontWeight="medium"
                  >
                    Test
                  </text>

                  {/* Date labels on the right */}
                  <text
                    x={margin.left + chartWidth + 10}
                    y={y - 5}
                    fontSize="11"
                    fill="#6b7280"
                  >
                    {formatDate(window.train_start)} - {formatDate(window.train_end)}
                  </text>
                  <text
                    x={margin.left + chartWidth + 10}
                    y={y + 15}
                    fontSize="11"
                    fill="#6b7280"
                  >
                    {formatDate(window.test_start)} - {formatDate(window.test_end)}
                  </text>
                </g>
              );
            })}

            {/* X-axis date labels */}
            {(() => {
              const numLabels = 6;
              const labels = [];
              for (let i = 0; i <= numLabels; i++) {
                const date = new Date(
                  minDate.getTime() + (i / numLabels) * (maxDate.getTime() - minDate.getTime())
                );
                const x = dateToX(date);
                labels.push(
                  <g key={`date-${i}`}>
                    <line
                      x1={x}
                      y1={windows.length * 80 + 40}
                      x2={x}
                      y2={windows.length * 80 + 50}
                      stroke="#6b7280"
                      strokeWidth={1}
                    />
                    <text
                      x={x}
                      y={windows.length * 80 + 65}
                      textAnchor="middle"
                      fontSize="11"
                      fill="#6b7280"
                    >
                      {formatDate(date.toISOString())}
                    </text>
                  </g>
                );
              }
              return labels;
            })()}

            {/* Legend */}
            <g transform={`translate(${margin.left}, ${height - 30})`}>
              <rect x={0} y={0} width={20} height={15} fill="#3b82f6" opacity={0.7} rx={2} />
              <text x={25} y={12} fontSize="12" fill="#374151">
                Training Window
              </text>
              <rect x={150} y={0} width={20} height={15} fill="#10b981" opacity={0.7} rx={2} />
              <text x={175} y={12} fontSize="12" fill="#374151">
                Testing Window
              </text>
            </g>
          </svg>
        </div>
      </CardContent>
    </Card>
  );
}
