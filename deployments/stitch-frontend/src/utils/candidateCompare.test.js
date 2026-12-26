import { describe, expect, it } from "vitest";
import {
  compareEntry,
  distanceBetweenResourcesKm,
  valueEntryForResource,
} from "./candidateCompare";

function val(resourceId, value, priority) {
  return {
    source: "gem",
    source_id: priority + 1,
    value,
    priority,
    resource_id: resourceId,
  };
}

describe("compareEntry", () => {
  it("finds the entry for a field", () => {
    const compare = [{ field: "name", status: "match", values: [] }];
    expect(compareEntry(compare, "name")).toBe(compare[0]);
  });

  it("returns null for a missing field or missing compare", () => {
    expect(compareEntry([], "name")).toBeNull();
    expect(compareEntry(undefined, "name")).toBeNull();
  });
});

describe("valueEntryForResource", () => {
  const entry = {
    field: "name",
    status: "different",
    values: [val(101, "Burgan", 0), val(102, "Bergan", 1)],
  };

  it("returns the resource's winner-first entry", () => {
    expect(valueEntryForResource(entry, 102).value).toBe("Bergan");
  });

  it("returns null when the resource has no value", () => {
    expect(valueEntryForResource(entry, 999)).toBeNull();
    expect(valueEntryForResource(null, 101)).toBeNull();
  });
});

describe("distanceBetweenResourcesKm", () => {
  function compareWith(latitudes, longitudes) {
    return [
      { field: "latitude", status: "different", values: latitudes },
      { field: "longitude", status: "different", values: longitudes },
    ];
  }

  it("measures the great-circle distance between two resources", () => {
    // London to Paris, about 344 km.
    const compare = compareWith(
      [val(101, 51.5074, 0), val(102, 48.8566, 1)],
      [val(101, -0.1278, 0), val(102, 2.3522, 1)],
    );
    expect(distanceBetweenResourcesKm(compare, [101, 102])).toBeCloseTo(
      343.6,
      0,
    );
  });

  it("treats 0 as a real coordinate and takes the short way over the antimeridian", () => {
    // Two degrees of longitude at the equator, about 222 km.
    const compare = compareWith(
      [val(101, 0, 0), val(102, 0, 1)],
      [val(101, 179, 0), val(102, -179, 1)],
    );
    expect(distanceBetweenResourcesKm(compare, [101, 102])).toBeCloseTo(
      222.4,
      1,
    );
  });

  it("uses each resource's winning source", () => {
    const compare = compareWith(
      [val(101, 10, 0), val(102, 10, 1), val(102, 50, 2)],
      [val(101, 20, 0), val(102, 20, 1), val(102, 60, 2)],
    );
    expect(distanceBetweenResourcesKm(compare, [101, 102])).toBe(0);
  });

  it("returns null when a coordinate is missing or compare hasn't loaded", () => {
    const missingLongitude = compareWith(
      [val(101, 10, 0), val(102, 11, 1)],
      [val(101, 20, 0)],
    );
    expect(distanceBetweenResourcesKm(missingLongitude, [101, 102])).toBeNull();
    expect(distanceBetweenResourcesKm(undefined, [101, 102])).toBeNull();
  });

  it("returns null unless there are exactly two resources", () => {
    const compare = compareWith(
      [val(101, 10, 0), val(102, 11, 1), val(103, 12, 2)],
      [val(101, 20, 0), val(102, 21, 1), val(103, 22, 2)],
    );
    expect(distanceBetweenResourcesKm(compare, [101, 102, 103])).toBeNull();
    expect(distanceBetweenResourcesKm(compare, [101])).toBeNull();
  });
});
