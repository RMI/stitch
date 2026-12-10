import { describe, expect, it } from "vitest";
import {
  FIELD_META,
  MERGE_COMPARISON_CORE_FIELDS,
  MERGE_COMPARISON_OTHER_FIELDS,
} from "./fieldMeta";

// Mirrors MERGE_COMPARISON_LEAD_OTHER_FIELDS, which is private to the module.
const LEAD_FIELDS = ["facility_type", "facility_status"];

describe("merge comparison field constants", () => {
  it("defines the core comparison fields in display order", () => {
    expect(MERGE_COMPARISON_CORE_FIELDS).toEqual([
      "name",
      "country",
      "latitude",
      "longitude",
      "operator",
    ]);
  });

  it("keeps every core field a known FIELD_META key", () => {
    for (const key of MERGE_COMPARISON_CORE_FIELDS) {
      expect(FIELD_META[key]).toBeDefined();
    }
  });

  it("derives the other fields from FIELD_META, excluding core fields", () => {
    expect(MERGE_COMPARISON_OTHER_FIELDS).toEqual([
      "facility_type",
      "facility_status",
      "name_translated",
      "is_location_exact",
      "owner",
      "opening_year",
      "closing_year",
      "year",
      "is_year_exact",
      "waste_depth",
      "area_square_meters",
      "annual_incoming_waste_metric_tonnes",
      "waste_in_place_metric_tonnes",
      "ch4_emissions_metric_tonnes",
      "has_landfill_gas_collection",
      "gccs_collection_efficiency",
      "has_cover",
    ]);
  });

  it("keeps every other field a known FIELD_META key and excludes core fields", () => {
    for (const key of MERGE_COMPARISON_OTHER_FIELDS) {
      expect(FIELD_META[key]).toBeDefined();
      expect(MERGE_COMPARISON_CORE_FIELDS).not.toContain(key);
    }
  });

  it("leads the other fields with the most decision-relevant attributes", () => {
    expect(MERGE_COMPARISON_OTHER_FIELDS.slice(0, LEAD_FIELDS.length)).toEqual(
      LEAD_FIELDS,
    );
  });

  it("keeps FIELD_META order for the remaining other fields", () => {
    const remaining = MERGE_COMPARISON_OTHER_FIELDS.slice(LEAD_FIELDS.length);
    const fieldMetaOrder = Object.keys(FIELD_META).filter((key) =>
      remaining.includes(key),
    );

    expect(remaining).toEqual(fieldMetaOrder);
  });
});
