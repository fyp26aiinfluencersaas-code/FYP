"use client";

import { MessagesSquare } from "lucide-react";

import { useCommentSummary, usePeriod } from "@/lib/api/hooks";
import type { CommentSummary } from "@/lib/api/types";
import { periodLabel } from "@/lib/period";
import { formatCompact } from "@/lib/utils";
import { COMMENT_LABEL } from "@/lib/utils/labels";
import { CardHeader, GlassCard } from "@/components/ui/card";
import { EmptyState, LoadingBlock, QueryState } from "@/components/ui/states";

const BAR_COLOR = {
  accent: "bg-accent",
  success: "bg-success/80",
  warning: "bg-warning/80",
  danger: "bg-danger/80",
  neutral: "bg-subtle",
} as const;

function LabelBreakdown({ summary }: { summary: CommentSummary }) {
  return (
    <>
      <p className="text-3xl font-semibold tabular-nums">{formatCompact(summary.total)}</p>
      <p className="text-sm text-muted">
        comments classified <span className="text-subtle">of {formatCompact(summary.imported)} imported</span>
      </p>
      {summary.keyword_replies > 0 && (
        <p className="mt-1 text-xs text-subtle">
          {formatCompact(summary.keyword_replies)} requests only answer a “Comment …” call to action. They count as leads
          and stay out of themes.
        </p>
      )}
      <ul className="mt-5 space-y-3">
        {summary.by_label.map((item) => {
          const meta = COMMENT_LABEL[item.label];
          const share = item.count / summary.total;
          return (
            <li key={item.label}>
              <div className="mb-1 flex justify-between text-sm">
                <span>{meta.label}</span>
                <span className="text-muted tabular-nums">
                  {item.count} <span className="text-subtle">· {Math.round(share * 100)}%</span>
                </span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-pill bg-surface-strong">
                <div className={`h-full rounded-pill ${BAR_COLOR[meta.tone]}`} style={{ width: `${share * 100}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
    </>
  );
}

export function CommentSummaryCard() {
  const summary = useCommentSummary();
  const period = usePeriod();

  return (
    <GlassCard>
      <CardHeader title="Comment types" description={periodLabel(period)} />
      <QueryState
        query={summary}
        loading={<LoadingBlock label="Loading comment summary" />}
        isEmpty={(data) => data.imported === 0}
        empty={
          <EmptyState
            icon={MessagesSquare}
            title="No comments in this range"
            description="Pick a longer range, or import your reels to bring in their comments."
          />
        }
      >
        {(data) =>
          data.total === 0 ? (
            <EmptyState
              icon={MessagesSquare}
              title={`${formatCompact(data.imported)} comments imported`}
              description="None are classified yet. Sync comments sorts them into questions, requests, praise and more."
            />
          ) : (
            <LabelBreakdown summary={data} />
          )
        }
      </QueryState>
    </GlassCard>
  );
}
