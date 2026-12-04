"use client";

import { CalendarRange } from "lucide-react";
import { useId, useState } from "react";

import { usePeriod } from "@/lib/api/hooks";
import { isValidRange, PRESET_LABELS, writePeriod, type PeriodFilter } from "@/lib/period";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form";

const OPTIONS = [...(Object.keys(PRESET_LABELS) as (keyof typeof PRESET_LABELS)[]), "custom"] as const;
const OPTION_LABELS: Record<(typeof OPTIONS)[number], string> = { "30d": "30 days", "90d": "90 days", all: "All time", custom: "Custom" };

function today(): string {
  return new Date().toISOString().slice(0, 10);
}

function daysAgo(days: number): string {
  return new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10);
}

function CustomRange({ initial }: { initial: PeriodFilter }) {
  const [start, setStart] = useState(initial.period === "custom" ? initial.start : daysAgo(29));
  const [end, setEnd] = useState(initial.period === "custom" ? initial.end : today());
  const rangeOk = isValidRange(start, end);

  return (
    <form
      className="flex flex-wrap items-center gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (rangeOk) writePeriod({ period: "custom", start, end });
      }}
    >
      <CalendarRange aria-hidden className="size-4 text-subtle" />
      <Input type="date" aria-label="From" value={start} max={end} onChange={(event) => setStart(event.target.value)} className="h-9 w-auto" />
      <span className="text-sm text-subtle">to</span>
      <Input type="date" aria-label="To" value={end} min={start} onChange={(event) => setEnd(event.target.value)} className="h-9 w-auto" />
      <Button type="submit" size="sm" variant="secondary" disabled={!rangeOk}>
        Apply
      </Button>
      {!rangeOk && (
        <p role="alert" className="text-xs text-danger">
          Pick a start date on or before the end date.
        </p>
      )}
    </form>
  );
}

/** Picks the range the Dashboard and Comments pages show. The choice is shared and remembered. */
export function PeriodPicker({ className }: { className?: string }) {
  const period = usePeriod();
  const groupName = useId();
  const [showCustom, setShowCustom] = useState(false);
  const customOpen = showCustom || period.period === "custom";

  function choose(option: (typeof OPTIONS)[number]) {
    if (option === "custom") {
      setShowCustom(true);
      return;
    }
    setShowCustom(false);
    writePeriod({ period: option } satisfies PeriodFilter);
  }

  return (
    <div className={cn("flex flex-wrap items-center gap-2", className)}>
      <fieldset className="glass-inset flex gap-1 p-1">
        <legend className="sr-only">Date range</legend>
        {OPTIONS.map((option) => {
          const selected = option === "custom" ? customOpen : !customOpen && period.period === option;
          return (
            <label
              key={option}
              className={cn(
                "cursor-pointer rounded-lg px-3 py-1.5 text-sm transition-colors",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent",
                selected ? "bg-accent-soft text-ink" : "text-muted hover:text-ink",
              )}
            >
              <input
                type="radio"
                name={groupName}
                value={option}
                checked={selected}
                onChange={() => choose(option)}
                className="sr-only"
              />
              {OPTION_LABELS[option]}
            </label>
          );
        })}
      </fieldset>
      {/* Keyed on the saved range, so a reload shows the saved dates rather than the defaults. */}
      {customOpen && <CustomRange key={JSON.stringify(period)} initial={period} />}
    </div>
  );
}
