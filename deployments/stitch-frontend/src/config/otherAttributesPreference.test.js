import { afterEach, describe, expect, it, vi } from "vitest";
import {
  OTHER_ATTRIBUTES_STORAGE_KEY,
  getRememberedOtherAttributesOpen,
  rememberOtherAttributesOpen,
} from "./otherAttributesPreference";

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("otherAttributesPreference", () => {
  it("is closed until opened, then returns the last choice", () => {
    expect(getRememberedOtherAttributesOpen()).toBe(false);
    rememberOtherAttributesOpen(true);
    expect(getRememberedOtherAttributesOpen()).toBe(true);
    rememberOtherAttributesOpen(false);
    expect(getRememberedOtherAttributesOpen()).toBe(false);
  });

  it("ignores a stored value it did not write", () => {
    window.localStorage.setItem(OTHER_ATTRIBUTES_STORAGE_KEY, "nonsense");
    expect(getRememberedOtherAttributesOpen()).toBe(false);
  });

  it("stays closed when storage is unavailable, without throwing", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });

    expect(() => rememberOtherAttributesOpen(true)).not.toThrow();
    expect(getRememberedOtherAttributesOpen()).toBe(false);
  });
});
