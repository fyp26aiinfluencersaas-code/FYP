import { describe, expect, it } from "vitest";

import { safeNextPath } from "./redirect";

describe("safeNextPath", () => {
  it.each([null, "https://evil.example", "//evil.example", "/\\evil.example", "/%5cevil.example", "/%2f%2fevil.example", "/%00", "/%zz"])("rejects unsafe destination %s", (path) => {
    expect(safeNextPath(path)).toBe("/dashboard");
  });

  it("preserves a local destination and query", () => {
    expect(safeNextPath("/dna?tab=saved")).toBe("/dna?tab=saved");
  });
});
