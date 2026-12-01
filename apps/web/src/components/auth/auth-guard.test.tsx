import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";

import { AuthGuard } from "./auth-guard";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  getSession: vi.fn(),
  unsubscribe: vi.fn(),
  useMe: vi.fn(),
  pathname: "/dashboard",
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace }),
  usePathname: () => mocks.pathname,
}));
vi.mock("@/lib/config", () => ({ USE_MOCKS: false }));
vi.mock("@/lib/api/hooks", () => ({ useMe: mocks.useMe }));
vi.mock("@/lib/auth/supabase", () => ({
  getSupabase: () => ({ auth: {
    getSession: mocks.getSession,
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe: mocks.unsubscribe } } }),
  } }),
}));

beforeEach(() => {
  vi.clearAllMocks();
  mocks.pathname = "/dashboard";
  mocks.getSession.mockResolvedValue({ data: { session: { access_token: "test", user: { id: "creator-a" } } }, error: null });
  mocks.useMe.mockReturnValue({ isPending: false, isError: false, data: { profile: null } });
});

function showApp() {
  return render(<QueryClientProvider client={new QueryClient()}><AuthGuard><p>Private studio</p></AuthGuard></QueryClientProvider>);
}

it("sends a new creator to onboarding before rendering their dashboard", async () => {
  showApp();
  await waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/onboarding"));
  expect(screen.queryByText("Private studio")).not.toBeInTheDocument();
});

it("allows a returning creator with a saved profile into the app", async () => {
  mocks.useMe.mockReturnValue({ isPending: false, isError: false, data: { profile: { niche: "Food" } } });
  showApp();
  expect(await screen.findByText("Private studio")).toBeInTheDocument();
});

it("allows a new creator to reach the onboarding form", async () => {
  mocks.pathname = "/onboarding";
  showApp();
  expect(await screen.findByText("Private studio")).toBeInTheDocument();
});

it("keeps signed-out visitors out of the app", async () => {
  mocks.getSession.mockResolvedValue({ data: { session: null }, error: null });
  showApp();
  await waitFor(() => expect(mocks.replace).toHaveBeenCalledWith(expect.stringMatching(/^\/login\?next=/)));
  expect(screen.queryByText("Private studio")).not.toBeInTheDocument();
});
