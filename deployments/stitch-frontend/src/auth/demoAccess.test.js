import { afterEach, describe, expect, it } from "vitest";
import {
  DEMO_ACCESS_OPTIONS,
  demoHideSourcesHeaderValue,
  getDemoAccess,
  setDemoAccess,
} from "./demoAccess";

describe("demo access", () => {
  afterEach(() => {
    window.localStorage.clear();
  });

  it("defaults to all sources", () => {
    expect(getDemoAccess().key).toBe("all");
    expect(demoHideSourcesHeaderValue()).toBeNull();
  });

  it("remembers the chosen option", () => {
    setDemoAccess("no-waste-atlas");

    expect(getDemoAccess().key).toBe("no-waste-atlas");
    expect(demoHideSourcesHeaderValue()).toBe("waste_atlas");
  });

  it("falls back to all sources for an unknown stored value", () => {
    window.localStorage.setItem("stitch.demoAccess", "everything-please");

    expect(getDemoAccess().key).toBe("all");
  });

  it("only ever hides the two licensed sources", () => {
    const hidden = new Set(
      DEMO_ACCESS_OPTIONS.flatMap((option) => option.hiddenSources),
    );
    expect([...hidden].sort()).toEqual(["lmop", "waste_atlas"]);
  });
});
