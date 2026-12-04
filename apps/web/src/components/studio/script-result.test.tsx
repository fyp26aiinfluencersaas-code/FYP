import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { buildScript } from "@/lib/mocks/fixtures";

import { ScriptResult } from "./script-result";

const script = buildScript("scr_1", "dna_1", "Captions kaise hatayein", "mixed");

it("shows which comments a script answers", () => {
  render(
    <ScriptResult
      script={{
        ...script,
        audience: { theme: "Removing captions", intent: "request", size: 9, comments: ["Bhai captions kaise hatayein?"] },
      }}
    />,
  );

  expect(screen.getByText("Answers your comments")).toBeInTheDocument();
  expect(screen.getByText(/Written for 9 comments about “Removing captions”/)).toBeInTheDocument();
  expect(screen.getByText("Bhai captions kaise hatayein?")).toBeInTheDocument();
});

it("leaves the comments card out of a plain script", () => {
  render(<ScriptResult script={script} />);

  expect(screen.queryByText("Answers your comments")).not.toBeInTheDocument();
});
