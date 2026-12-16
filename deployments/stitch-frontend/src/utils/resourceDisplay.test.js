import { describe, expect, it } from "vitest";
import {
  deriveProvenance,
  formatValue,
  getResourceField,
  isPrimitive,
  normalizeResourceListItem,
} from "./resourceDisplay";

describe("resourceDisplay utilities", () => {
  it("formats booleans as Yes/No and other values as text", () => {
    expect(formatValue(true)).toBe("Yes");
    expect(formatValue(false)).toBe("No");
    expect(formatValue(0.75)).toBe("0.75");
    expect(formatValue("Active")).toBe("Active");
  });

  it("derives field provenance using source order for duplicate matches", () => {
    const resource = {
      data: {
        id: 1,
        name: "Shared field",
        operator: "Arabian",
        owners: [{ name: "Operator" }],
      },
      source_data: {
        osm: [{ name: "Shared field" }],
        lmop: [{ name: "Shared field", operator: "Arabian" }],
        ghgrp: [],
        llm: [],
      },
    };

    expect(deriveProvenance(resource)).toEqual({
      name: "lmop",
      operator: "lmop",
    });
  });

  it("normalizes flat resource items into data without metadata fields", () => {
    const resource = {
      id: "field-1",
      source_data: {
        osm: [{ name: "Burgan", operator: "Arabian" }],
        lmop: [],
        ghgrp: [],
        llm: [],
      },
      repointed_to: null,
      constituents: [],
      provenance: { name: "osm" },
      name: "Burgan",
      operator: "Arabian",
    };

    const normalized = normalizeResourceListItem(resource);

    expect(normalized.id).toBe("field-1");
    expect(normalized.data).toEqual({
      name: "Burgan",
      operator: "Arabian",
    });
    expect(normalized.data).not.toHaveProperty("source_data");
    expect(normalized.provenance).toEqual({ name: "osm" });
  });

  it("returns already-normalized resources unchanged", () => {
    const resource = {
      id: "field-1",
      data: { name: "Burgan" },
      provenance: { name: "osm" },
    };

    expect(normalizeResourceListItem(resource)).toBe(resource);
  });

  it("prefers normalized data values when reading fields", () => {
    expect(
      getResourceField(
        { name: "Top-level", data: { name: "Normalized" } },
        "name",
      ),
    ).toBe("Normalized");
  });

  it("treats scalar and empty values as primitive", () => {
    expect(isPrimitive(null)).toBe(true);
    expect(isPrimitive("value")).toBe(true);
    expect(isPrimitive(1)).toBe(true);
    expect(isPrimitive(false)).toBe(true);
    expect(isPrimitive({ value: 1 })).toBe(false);
    expect(isPrimitive([1])).toBe(false);
  });
});
