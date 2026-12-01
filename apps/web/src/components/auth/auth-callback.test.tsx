import { render, screen, waitFor } from "@testing-library/react";
import { StrictMode } from "react";
import { beforeEach, expect, it, vi } from "vitest";

import { AuthCallback } from "./auth-callback";

const mocks = vi.hoisted(() => ({ replace: vi.fn(), exchange: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: mocks.replace }) }));
vi.mock("@/lib/auth/supabase", () => ({ getSupabase: () => ({ auth: { exchangeCodeForSession: mocks.exchange } }) }));

beforeEach(() => {
  vi.clearAllMocks();
  window.history.replaceState(null, "", "/auth/callback?code=single-use&next=%2Fstudio");
});

it("exchanges a code once under Strict Mode and removes it from the URL", async () => {
  mocks.exchange.mockResolvedValue({ error: null });
  render(<StrictMode><AuthCallback /></StrictMode>);
  await waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/studio"));
  expect(mocks.exchange).toHaveBeenCalledExactlyOnceWith("single-use");
  expect(window.location.search).toBe("");
});

it("keeps a failed exchange on the callback screen with a retry path", async () => {
  mocks.exchange.mockResolvedValue({ error: { message: "Expired" } });
  render(<AuthCallback />);
  expect(await screen.findByText(/expired or was already used/)).toBeInTheDocument();
  expect(mocks.replace).not.toHaveBeenCalled();
});

it("handles a failed network request without navigating into the app", async () => {
  mocks.exchange.mockRejectedValue(new Error("Network unavailable"));
  render(<AuthCallback />);
  expect(await screen.findByText(/Check your connection/)).toBeInTheDocument();
  expect(mocks.replace).not.toHaveBeenCalled();
});
