import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";

import { commentThemesFixture } from "@/lib/mocks/fixtures";

import { CommentThemes } from "./comment-themes";

const mocks = vi.hoisted(() => ({ push: vi.fn(), mutate: vi.fn(), start: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: mocks.push }) }));
vi.mock("@/lib/api/hooks", () => ({
  useCommentThemes: () => ({ isPending: false, isError: false, data: { items: commentThemesFixture, next_cursor: null } }),
  useScriptFromTheme: mocks.start,
}));

beforeEach(() => {
  vi.clearAllMocks();
  mocks.start.mockReturnValue({ mutate: mocks.mutate, isPending: false, isError: false, error: null });
});

it("starts a script from the theme and opens the studio on it", async () => {
  mocks.mutate.mockImplementation((_input, options: { onSuccess: (data: { job_id: string }) => void }) =>
    options.onSuccess({ job_id: "job_1" }),
  );
  render(<CommentThemes />);

  await userEvent.click(screen.getAllByRole("button", { name: "Script it" })[0]);

  expect(mocks.mutate).toHaveBeenCalledWith({ theme_id: "th_01" }, expect.anything());
  expect(mocks.push).toHaveBeenCalledWith("/studio?job=job_1&theme=th_01");
});

it("says why a theme can't be scripted", () => {
  mocks.start.mockReturnValue({
    mutate: mocks.mutate,
    isPending: false,
    isError: true,
    error: new Error("Analyse at least one reel in the DNA library first."),
  });
  render(<CommentThemes />);

  expect(screen.getAllByRole("alert")[0]).toHaveTextContent("Analyse at least one reel");
});
