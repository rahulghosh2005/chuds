'use client';

import React, { useMemo } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

interface RiskMapVisualizerProps {
  neutralZone: [number, number];
  positionScaler: string;
  maxExposure: number;
  className?: string;
}

export function RiskMapVisualizer({
  neutralZone,
  positionScaler,
  maxExposure,
  className,
}: RiskMapVisualizerProps) {
  const [lowerBound, upperBound] = neutralZone;

  // Generate data points for the risk map curve
  const riskMapData = useMemo(() => {
    const points: { forecast: number; signal: number }[] = [];
    
    // Sample from -1 to 1 with 200 points
    for (let i = -100; i <= 100; i++) {
      const forecast = i / 100;
      let signal = 0;

      if (forecast < lowerBound) {
        // Below neutral zone - short signal (negative)
        const forecastRange = Math.abs(lowerBound) + 1.0;
        const distanceBelow = lowerBound - forecast;
        const normalized = Math.min(distanceBelow / forecastRange, 1.0);
        signal = -normalized;
      } else if (forecast > upperBound) {
        // Above neutral zone - long signal (positive)
        const forecastRange = Math.abs(upperBound) + 1.0;
        const distanceAbove = forecast - upperBound;
        const normalized = Math.min(distanceAbove / forecastRange, 1.0);
        signal = normalized;
      } else {
        // Within neutral zone - zero signal
        signal = 0;
      }

      // Apply max exposure cap
      signal = Math.max(-maxExposure, Math.min(maxExposure, signal));

      points.push({ forecast, signal });
    }

    return points;
  }, [lowerBound, upperBound, maxExposure]);

  // SVG dimensions
  const width = 600;
  const height = 400;
  const margin = { top: 20, right: 20, bottom: 40, left: 60 };
  const chartWidth = width - margin.left - margin.right;
  const chartHeight = height - margin.top - margin.bottom;

  // Scales
  const xScale = (x: number) => margin.left + ((x + 1) / 2) * chartWidth;
  const yScale = (y: number) => margin.top + chartHeight - ((y + 1) / 2) * chartHeight;

  // Generate path for the risk map curve
  const pathData = riskMapData
    .map((point, index) => {
      const x = xScale(point.forecast);
      const y = yScale(point.signal);
      return `${index === 0 ? 'M' : 'L'} ${x} ${y}`;
    })
    .join(' ');

  // Draw neutral zone rectangle
  const neutralZoneX1 = xScale(lowerBound);
  const neutralZoneX2 = xScale(upperBound);
  const neutralZoneY1 = margin.top;
  const neutralZoneY2 = margin.top + chartHeight;

  // Draw max exposure lines
  const maxExposureY = yScale(maxExposure);
  const minExposureY = yScale(-maxExposure);

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Risk Map Visualization</CardTitle>
        <CardDescription>
          Position signal vs forecast value (neutral zone: [{lowerBound.toFixed(3)}, {upperBound.toFixed(3)}])
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <svg width={width} height={height} className="border rounded">
            {/* Grid lines */}
            <g className="text-gray-400">
              {/* Horizontal grid lines */}
              {[-1, -0.5, 0, 0.5, 1].map((value) => {
                const y = yScale(value);
                return (
                  <g key={`hgrid-${value}`}>
                    <line
                      x1={margin.left}
                      y1={y}
                      x2={margin.left + chartWidth}
                      y2={y}
                      stroke="#e5e7eb"
                      strokeDasharray="2 2"
                    />
                    <text
                      x={margin.left - 10}
                      y={y + 4}
                      textAnchor="end"
                      fontSize="12"
                      fill="#6b7280"
                    >
                      {value.toFixed(1)}
                    </text>
                  </g>
                );
              })}
              {/* Vertical grid lines */}
              {[-1, -0.5, 0, 0.5, 1].map((value) => {
                const x = xScale(value);
                return (
                  <g key={`vgrid-${value}`}>
                    <line
                      x1={x}
                      y1={margin.top}
                      x2={x}
                      y2={margin.top + chartHeight}
                      stroke="#e5e7eb"
                      strokeDasharray="2 2"
                    />
                    <text
                      x={x}
                      y={margin.top + chartHeight + 20}
                      textAnchor="middle"
                      fontSize="12"
                      fill="#6b7280"
                    >
                      {value.toFixed(1)}
                    </text>
                  </g>
                );
              })}
            </g>

            {/* Neutral zone fill */}
            <rect
              x={neutralZoneX1}
              y={neutralZoneY1}
              width={neutralZoneX2 - neutralZoneX1}
              height={chartHeight}
              fill="#fef3c7"
              opacity={0.5}
            />

            {/* Max exposure lines */}
            <line
              x1={margin.left}
              y1={maxExposureY}
              x2={margin.left + chartWidth}
              y2={maxExposureY}
              stroke="#ef4444"
              strokeDasharray="3 3"
              strokeWidth={1}
            />
            <text
              x={margin.left + chartWidth + 5}
              y={maxExposureY + 4}
              fontSize="11"
              fill="#ef4444"
            >
              Max Exposure ({maxExposure.toFixed(1)})
            </text>
            <line
              x1={margin.left}
              y1={minExposureY}
              x2={margin.left + chartWidth}
              y2={minExposureY}
              stroke="#ef4444"
              strokeDasharray="3 3"
              strokeWidth={1}
            />
            <text
              x={margin.left + chartWidth + 5}
              y={minExposureY + 4}
              fontSize="11"
              fill="#ef4444"
            >
              Min Exposure ({-maxExposure.toFixed(1)})
            </text>

            {/* Zero line */}
            <line
              x1={margin.left}
              y1={yScale(0)}
              x2={margin.left + chartWidth}
              y2={yScale(0)}
              stroke="#9ca3af"
              strokeWidth={1}
            />

            {/* Risk map curve */}
            <path
              d={pathData}
              fill="none"
              stroke="#3b82f6"
              strokeWidth={2}
            />

            {/* Neutral zone labels */}
            <text
              x={(neutralZoneX1 + neutralZoneX2) / 2}
              y={margin.top + chartHeight + 35}
              textAnchor="middle"
              fontSize="11"
              fill="#92400e"
              fontWeight="semibold"
            >
              Neutral Zone
            </text>

            {/* Axes */}
            <text
              x={margin.left + chartWidth / 2}
              y={height - 5}
              textAnchor="middle"
              fontSize="14"
              fill="#374151"
              fontWeight="medium"
            >
              Forecast Value
            </text>
            <text
              x={20}
              y={margin.top + chartHeight / 2}
              textAnchor="middle"
              fontSize="14"
              fill="#374151"
              fontWeight="medium"
              transform={`rotate(-90, 20, ${margin.top + chartHeight / 2})`}
            >
              Position Signal
            </text>

            {/* Axis arrows */}
            <line
              x1={margin.left + chartWidth}
              y1={margin.top + chartHeight / 2}
              x2={margin.left + chartWidth + 10}
              y2={margin.top + chartHeight / 2}
              stroke="#374151"
              strokeWidth={2}
              markerEnd="url(#arrowhead)"
            />
            <line
              x1={margin.left}
              y1={margin.top}
              x2={margin.left}
              y2={margin.top - 10}
              stroke="#374151"
              strokeWidth={2}
              markerEnd="url(#arrowhead)"
            />

            {/* Arrow marker definition */}
            <defs>
              <marker
                id="arrowhead"
                markerWidth="10"
                markerHeight="10"
                refX="9"
                refY="3"
                orient="auto"
              >
                <polygon points="0 0, 10 3, 0 6" fill="#374151" />
              </marker>
            </defs>
          </svg>
        </div>

        {/* Legend */}
        <div className="mt-4 flex flex-wrap gap-4 text-sm">
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 bg-blue-500 rounded"></div>
            <span>Position Signal</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 bg-yellow-200 rounded"></div>
            <span>Neutral Zone (No Trading)</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-1 h-4 bg-red-500"></div>
            <span>Max Exposure Limits</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
