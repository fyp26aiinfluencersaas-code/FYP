import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { LoginPanel } from "./login-panel";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
vi.mock("@/lib/config", () => ({ USE_MOCKS: false }));
vi.mock("@/lib/auth/supabase", () => ({ getSupabase: () => null }));

it("blocks live sign-in and sign-up when Supabase is missing instead of bypassing login", () => {
  render(<LoginPanel />);
  expect(screen.getByRole("alert")).toHaveTextContent("Sign-in is temporarily unavailable");
  expect(screen.getByRole("button", { name: "Sign in" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Continue with Google" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Create account with this email" })).toBeDisabled();
});
