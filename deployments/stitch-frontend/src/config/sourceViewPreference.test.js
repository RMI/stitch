import { afterEach, describe, expect, it, vi } from "vitest";
import {
  DEFAULT_SOURCE_VIEW,
  SOURCE_VIEW_STORAGE_KEY,
  getRememberedSourceView,
  rememberSourceView,
} from "./sourceViewPreference";

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("sourceViewPreference", () => {
  it("returns the view it was given, or the default before that", () => {
    expect(getRememberedSourceView()).toBe(DEFAULT_SOURCE_VIEW);
    rememberSourceView("count");
    expect(getRememberedSourceView()).toBe("count");
  });

  it("ignores a stored value that is not a view", () => {
    window.localStorage.setItem(SOURCE_VIEW_STORAGE_KEY, "nonsense");
    expect(getRememberedSourceView()).toBe(DEFAULT_SOURCE_VIEW);
  });

  it("uses the default when storage is unavailable, without throwing", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });

    expect(() => rememberSourceView("count")).not.toThrow();
    expect(getRememberedSourceView()).toBe(DEFAULT_SOURCE_VIEW);
  });
});
