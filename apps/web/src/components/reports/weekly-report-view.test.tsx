import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";

import { ApiRequestError } from "@/lib/api/client";
import type { WeeklyReport } from "@/lib/api/types";
import { weeklyReportFixture } from "@/lib/mocks/fixtures";

import { WeeklyReportView } from "./weekly-report-view";

const mocks = vi.hoisted(() => ({ report: vi.fn() }));
vi.mock("@/lib/api/hooks", () => ({
  queryKeys: { weeklyReport: ["weekly-report"] },
  useWeeklyReport: mocks.report,
  useBuildWeeklyReport: () => ({ mutate: vi.fn(), isPending: false, data: undefined }),
  useJob: () => ({ data: undefined, error: null }),
}));

const QUIET_WEEK: WeeklyReport = {
  week_start: "2026-11-23",
  headline: "No new reels this week. Post one, and next week's report will compare it.",
  wins: [],
  losses: [],
  themes: [],
  ideas: [],
};

function showReport(result: object) {
  mocks.report.mockReturnValue({ isPending: false, isError: false, error: null, ...result });
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <WeeklyReportView />
    </QueryClientProvider>,
  );
}

beforeEach(() => vi.clearAllMocks());

it("offers to build the first report when there is none", () => {
  const notReady = new ApiRequestError(404, "report_not_ready", "No weekly report yet.");
  showReport({ isError: true, error: notReady });

  expect(screen.getByText("Your first report arrives Monday")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Build it now" })).toBeInTheDocument();
});

it("shows a built report for a week with no new reels instead of asking to build again", () => {
  showReport({ data: QUIET_WEEK });

  expect(screen.getByText(QUIET_WEEK.headline)).toBeInTheDocument();
  expect(screen.getByText(/No ideas yet/)).toBeInTheDocument();
  expect(screen.queryByText("Your first report arrives Monday")).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Wins" })).not.toBeInTheDocument();
});

it("lists wins, losses and ideas from a full report", () => {
  showReport({ data: weeklyReportFixture });

  expect(screen.getByText(weeklyReportFixture.headline)).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Wins" })).toBeInTheDocument();
  expect(screen.getByText(weeklyReportFixture.wins[0]!.title)).toBeInTheDocument();
  expect(screen.getByText(weeklyReportFixture.losses[0]!.title)).toBeInTheDocument();
  expect(screen.getAllByRole("link", { name: /Script it/ })).toHaveLength(weeklyReportFixture.ideas.length);
});
