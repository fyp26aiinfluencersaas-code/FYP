import { render, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";

import { commentSummaryFixture } from "@/lib/mocks/fixtures";

import { CommentSummaryCard } from "./comment-summary-card";

const mocks = vi.hoisted(() => ({ summary: vi.fn() }));
vi.mock("@/lib/api/hooks", () => ({
  useCommentSummary: mocks.summary,
  usePeriod: () => ({ period: "30d" }),
}));

function showSummary(data: typeof commentSummaryFixture) {
  mocks.summary.mockReturnValue({ isPending: false, isError: false, data });
  render(<CommentSummaryCard />);
}

beforeEach(() => vi.clearAllMocks());

it("says how many requests only answer a call to action", () => {
  showSummary({ ...commentSummaryFixture, keyword_replies: 120 });

  expect(screen.getByText(/120 requests only answer a “Comment …” call to action/)).toBeInTheDocument();
});

it("leaves the note out when there are no keyword replies", () => {
  showSummary({ ...commentSummaryFixture, keyword_replies: 0 });

  expect(screen.getByText("comments classified", { exact: false })).toBeInTheDocument();
  expect(screen.queryByText(/call to action/)).not.toBeInTheDocument();
});
