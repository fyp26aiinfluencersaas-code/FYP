"use client";

import { ChartLine } from "lucide-react";
import dynamic from "next/dynamic";

import { useAnalyticsOverview } from "@/lib/api/hooks";
import { formatDateRange } from "@/lib/period";
import { CardHeader, GlassCard } from "@/components/ui/card";
import { EmptyState, QueryState, Skeleton } from "@/components/ui/states";

// Recharts is heavy. Load it only when the chart renders (frontend.md, performance 2).
const ViewsChart = dynamic(() => import("./views-chart").then((module) => module.ViewsChart), {
  ssr: false,
  loading: () => <Skeleton className="h-64 w-full" />,
});

export function ViewsTrend({ className }: { className?: string }) {
  const overview = useAnalyticsOverview();
  const data = overview.data;
  const weekly = data?.trend_bucket === "week";
  const description = data
    ? `Views of reels posted ${formatDateRange(data.start, data.end)}, by the ${weekly ? "week" : "day"} they were posted`
    : "Views of your reels by the day they were posted";

  return (
    <GlassCard className={className}>
      <CardHeader title={weekly ? "Weekly views" : "Daily views"} description={description} />
      <QueryState
        query={overview}
        loading={<Skeleton className="h-64 w-full" />}
        isEmpty={(result) => result.trend.every((point) => point.views === 0)}
        empty={
          <EmptyState
            icon={ChartLine}
            title="No reels posted in this range"
            description="Pick a longer range, such as 90 days or All time, or import your reels."
          />
        }
      >
        {(result) => <ViewsChart points={result.trend} bucket={result.trend_bucket} />}
      </QueryState>
    </GlassCard>
  );
}
