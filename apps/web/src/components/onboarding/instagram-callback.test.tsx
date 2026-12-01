import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";

import { InstagramCallback } from "./instagram-callback";

const mocks = vi.hoisted(() => ({ finish: vi.fn(), select: vi.fn(), mutate: vi.fn(), retry: vi.fn() }));
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams("code=example&state=signed") }));
vi.mock("@/lib/api/hooks", () => ({
  queryKeys: { me: ["me"], reels: ["reels"], overview: ["overview"] },
  useFinishInstagramConnect: mocks.finish,
  useSelectInstagramAccount: mocks.select,
  useImportInstagram: () => ({ mutate: mocks.retry, isError: false }),
  useJob: () => ({ data: { status: "done", progress: 1, result: { reels: 21, comments: 12 } } }),
}));

beforeEach(() => {
  vi.clearAllMocks();
  mocks.select.mockReturnValue({ mutate: mocks.mutate, isPending: false, isSuccess: false, isError: false });
});

function showCallback() {
  return render(<QueryClientProvider client={new QueryClient()}><InstagramCallback /></QueryClientProvider>);
}

it("lets the creator choose only from the accounts returned by Meta", async () => {
  mocks.finish.mockReturnValue({ mutate: vi.fn(), isSuccess: true, data: {
    connection_id: "connection-1", accounts: [{ id: "account-1", username: "food.creator" }, { id: "account-2", username: "tech.creator" }],
  } });
  showCallback();
  await userEvent.click(screen.getByRole("button", { name: "@tech.creator" }));
  expect(mocks.mutate).toHaveBeenCalledWith({ connection_id: "connection-1", account_id: "account-2" });
});

it("shows the actual import result for a connected account", () => {
  mocks.finish.mockReturnValue({ mutate: vi.fn(), isSuccess: true, data: {
    instagram: { username: "food.creator" }, job_id: "job-1",
  } });
  showCallback();
  expect(screen.getByText("Imported 21 reels and 12 comments")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Go to dashboard/ })).toHaveAttribute("href", "/dashboard");
});

it("shows a recoverable connection error", () => {
  mocks.finish.mockReturnValue({ mutate: vi.fn(), isSuccess: false, isError: true,
    error: new Error("Meta did not share an Instagram account.") });
  showCallback();
  expect(screen.getByText("Meta did not share an Instagram account.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Back to setup" })).toHaveAttribute("href", "/onboarding");
});
