import { describe, expect, it } from "vitest";
import { formatNameWithCount, formatShare } from "./metrics";

describe("formatNameWithCount", () => {
  it.each([
    [2480, "GEM (2,480)"],
    [0, "GEM (0)"],
    [undefined, "GEM"],
  ])("shows a count of %s as %s", (count, expected) => {
    expect(formatNameWithCount("GEM", count)).toBe(expected);
  });
});

describe("formatShare", () => {
  it.each([
    [3789, 77412, "4.9%"],
    [0, 50, "0.0%"],
    [50, 50, "100.0%"],
    [1, 5000, "<0.1%"],
    [0, 0, "–"],
  ])("shows %s of %s as %s", (part, total, expected) => {
    expect(formatShare(part, total)).toBe(expected);
  });
});
