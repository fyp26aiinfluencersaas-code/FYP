import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { DEFAULT_PERIOD, readPeriod, writePeriod } from "@/lib/period";

import { PeriodPicker } from "./period-picker";

describe("PeriodPicker", () => {
  beforeEach(() => {
    window.localStorage.clear();
    writePeriod(DEFAULT_PERIOD);
  });

  it("starts on the last 30 days", () => {
    render(<PeriodPicker />);

    expect(screen.getByRole("radio", { name: "30 days" })).toBeChecked();
  });

  it("saves a preset for every page that shows a range", async () => {
    render(<PeriodPicker />);

    await userEvent.click(screen.getByRole("radio", { name: "All time" }));

    expect(screen.getByRole("radio", { name: "All time" })).toBeChecked();
    expect(readPeriod()).toEqual({ period: "all" });
    expect(JSON.parse(window.localStorage.getItem("fyp.period") ?? "null")).toEqual({ period: "all" });
  });

  it("applies custom dates only when the start is not after the end", async () => {
    render(<PeriodPicker />);
    await userEvent.click(screen.getByRole("radio", { name: "Custom" }));

    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-10-31" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-10-01" } });

    expect(screen.getByRole("alert")).toHaveTextContent("Pick a start date on or before the end date.");
    expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-09-01" } });
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));

    expect(readPeriod()).toEqual({ period: "custom", start: "2026-09-01", end: "2026-10-01" });
  });
});
