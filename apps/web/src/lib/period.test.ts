import { describe, expect, it } from "vitest";

import { DEFAULT_PERIOD, formatDateRange, parsePeriod, periodLabel, periodQuery } from "./period";

describe("periodQuery", () => {
  it("sends only the preset for 30 days, 90 days and all time", () => {
    expect(periodQuery({ period: "90d" })).toBe("?period=90d");
    expect(periodQuery({ period: "all" })).toBe("?period=all");
  });

  it("adds both dates for a custom range", () => {
    expect(periodQuery({ period: "custom", start: "2026-10-01", end: "2026-10-31" })).toBe(
      "?period=custom&start=2026-10-01&end=2026-10-31",
    );
  });
});

describe("parsePeriod", () => {
  it("restores a saved custom range", () => {
    const saved = { period: "custom", start: "2026-09-01", end: "2026-09-30" };

    expect(parsePeriod(JSON.stringify(saved))).toEqual(saved);
  });

  it("falls back to the default for missing, damaged or reversed values", () => {
    expect(parsePeriod(null)).toEqual(DEFAULT_PERIOD);
    expect(parsePeriod("{not json")).toEqual(DEFAULT_PERIOD);
    expect(parsePeriod(JSON.stringify({ period: "custom", start: "2026-09-30", end: "2026-09-01" }))).toEqual(DEFAULT_PERIOD);
    expect(parsePeriod(JSON.stringify({ period: "7d" }))).toEqual(DEFAULT_PERIOD);
  });
});

describe("labels", () => {
  it("names presets and formats custom ranges", () => {
    expect(periodLabel({ period: "all" })).toBe("All time");
    expect(periodLabel({ period: "custom", start: "2026-10-01", end: "2026-10-31" })).toBe("Oct 1, 2026 – Oct 31, 2026");
  });

  it("shows a single day once", () => {
    expect(formatDateRange("2026-10-16", "2026-10-16")).toBe("Oct 16, 2026");
  });
});
