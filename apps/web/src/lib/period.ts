/*
 * The date range the Dashboard and Comments pages show. One choice is shared by both pages and
 * remembered in localStorage, so switching pages or reloading keeps it.
 */

import type { PeriodPreset } from "@/lib/api/types";

export type PeriodFilter =
  | { period: Exclude<PeriodPreset, "custom"> }
  | { period: "custom"; start: string; end: string }; // ISO dates, both days included

export const DEFAULT_PERIOD: PeriodFilter = { period: "30d" };

export const PRESET_LABELS: Record<Exclude<PeriodPreset, "custom">, string> = {
  "30d": "Last 30 days",
  "90d": "Last 90 days",
  all: "All time",
};

const STORAGE_KEY = "fyp.period";
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

let current: PeriodFilter | null = null;
const listeners = new Set<() => void>();

export function isValidRange(start: string, end: string): boolean {
  return ISO_DATE.test(start) && ISO_DATE.test(end) && start <= end;
}

/** Reads a saved choice. Anything damaged or out of date falls back to the default. */
export function parsePeriod(raw: string | null): PeriodFilter {
  try {
    const value: unknown = raw ? JSON.parse(raw) : null;
    if (typeof value !== "object" || value === null || !("period" in value)) return DEFAULT_PERIOD;
    const { period } = value;
    if (period === "30d" || period === "90d" || period === "all") return { period };
    if (period === "custom" && "start" in value && "end" in value) {
      const { start, end } = value;
      if (typeof start === "string" && typeof end === "string" && isValidRange(start, end)) {
        return { period, start, end };
      }
    }
  } catch {
    // A damaged saved value falls back to the default.
  }
  return DEFAULT_PERIOD;
}

export function readPeriod(): PeriodFilter {
  if (current) return current;
  try {
    current = parsePeriod(window.localStorage.getItem(STORAGE_KEY));
  } catch {
    current = DEFAULT_PERIOD;
  }
  return current;
}

export function writePeriod(filter: PeriodFilter): void {
  current = filter;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(filter));
  } catch {
    // Storage can be blocked (private mode). The choice then lasts for this page view only.
  }
  listeners.forEach((notify) => notify());
}

export function subscribePeriod(notify: () => void): () => void {
  listeners.add(notify);
  return () => listeners.delete(notify);
}

/** The query string the API expects, for example "?period=custom&start=2026-10-01&end=2026-10-31". */
export function periodQuery(filter: PeriodFilter): string {
  const params = new URLSearchParams({ period: filter.period });
  if (filter.period === "custom") {
    params.set("start", filter.start);
    params.set("end", filter.end);
  }
  return `?${params.toString()}`;
}

const dayFormatter = new Intl.DateTimeFormat("en", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/** "Oct 4, 2026 – Dec 4, 2026". Dates are whole days in UTC, as the API counts them. */
export function formatDateRange(start: string, end: string): string {
  const [first, last] = [start, end].map((day) => dayFormatter.format(new Date(`${day}T00:00:00Z`)));
  return first === last ? first : `${first} – ${last}`;
}

export function periodLabel(filter: PeriodFilter): string {
  return filter.period === "custom" ? formatDateRange(filter.start, filter.end) : PRESET_LABELS[filter.period];
}
