"use client";

import * as React from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  useActiveTooltipDataPoints,
  useActiveTooltipLabel,
  useIsTooltipActive,
  XAxis,
  YAxis,
} from "recharts";

interface UsagePoint {
  date: string;
  queries: number;
}

// Demo usage series — no usage-metrics backend exists yet. Deterministic
// (no Math.random) so server and client renders match exactly.
function buildUsageData(): UsagePoint[] {
  const days = 14;
  const now = new Date();
  const points: UsagePoint[] = [];
  for (let i = days - 1; i >= 0; i--) {
    const date = new Date(now);
    date.setDate(now.getDate() - i);
    const dayOfWeek = date.getDay();
    const weekendDip = dayOfWeek === 0 || dayOfWeek === 6 ? 0.45 : 1;
    const base = 18 + Math.sin(i / 2) * 6;
    const queries = Math.max(2, Math.round(base * weekendDip));
    points.push({ date: date.toISOString().slice(0, 10), queries });
  }
  return points;
}

function formatDayLabel(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function ChartTooltip() {
  const isActive = useIsTooltipActive();
  const label = useActiveTooltipLabel();
  const dataPoints = useActiveTooltipDataPoints<UsagePoint>();

  if (!isActive || !dataPoints || dataPoints.length === 0 || !label) return null;

  return (
    <div className="rounded-md border border-border bg-popover px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold text-foreground">{dataPoints[0].queries} queries</p>
      <p className="text-muted-foreground">{formatDayLabel(String(label))}</p>
    </div>
  );
}

export function ApiUsageChart() {
  const data = React.useMemo(buildUsageData, []);

  return (
    <div className="h-56 w-full rounded-lg border border-border bg-surface p-4">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="hsl(var(--border))" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={formatDayLabel}
            stroke="hsl(var(--muted-foreground))"
            fontSize={11}
            tickLine={false}
            axisLine={false}
            interval={2}
          />
          <YAxis
            stroke="hsl(var(--muted-foreground))"
            fontSize={11}
            tickLine={false}
            axisLine={false}
            width={28}
          />
          <Tooltip content={<ChartTooltip />} cursor={{ stroke: "hsl(var(--border))" }} />
          <Line
            type="monotone"
            dataKey="queries"
            stroke="hsl(var(--primary))"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, fill: "hsl(var(--primary))", stroke: "hsl(var(--surface))", strokeWidth: 2 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
