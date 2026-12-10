/**
 * Field metadata dictionary.
 * Maps JSON payload keys to display configuration.
 * `section` groups fields into page sections on the detail view.
 * `options` lists every value the API accepts for a fixed-value field, so
 * manual edit offers a dropdown instead of free text. These must match the
 * Literal types in packages/stitch-ogsi/src/stitch/ogsi/model/types.py --
 * a value missing here cannot be chosen, and a value the API no longer
 * accepts would be rejected on save. Yes/No fields are booleans; the API
 * reads "Yes"/"No" as true/false.
 */
export const FIELD_META = {
  // Identity & Location
  name: { label: "Name", section: "identity" },
  name_translated: { label: "Name (English)", section: "identity" },
  country: { label: "Country", section: "identity" },
  latitude: { label: "Latitude", section: "identity" },
  longitude: { label: "Longitude", section: "identity" },
  is_location_exact: {
    label: "Exact Location?",
    section: "identity",
    options: ["Yes", "No"],
  },

  // Operations
  facility_type: {
    label: "Facility Type",
    section: "operations",
    options: [
      "Sanitary Landfill",
      "Controlled Dumpsite",
      "Dumpsite",
      "Incineration Facility",
      "Transfer Station",
      "Recycling Center",
      "Not a Waste Facility",
      "Non-Municipal Waste Landfill",
    ],
  },
  facility_status: {
    label: "Facility Status",
    section: "operations",
    options: ["Active", "Inactive"],
  },
  operator: { label: "Operator", section: "operations" },
  owner: { label: "Owner", section: "operations" },
  opening_year: { label: "Opening Year", section: "operations" },
  closing_year: { label: "Closing Year", section: "operations" },

  // Waste
  year: { label: "Data Year", section: "waste" },
  is_year_exact: {
    label: "Exact Data Year?",
    section: "waste",
    options: ["Yes", "No"],
  },
  waste_depth: {
    label: "Waste Depth",
    section: "waste",
    options: ["<=5m", ">5m"],
  },
  area_square_meters: { label: "Area (m²)", section: "waste" },
  annual_incoming_waste_metric_tonnes: {
    label: "Annual Incoming Waste (t)",
    section: "waste",
  },
  waste_in_place_metric_tonnes: {
    label: "Waste in Place (t)",
    section: "waste",
  },
  ch4_emissions_metric_tonnes: {
    label: "CH₄ Emissions (t/yr)",
    section: "waste",
  },
  has_landfill_gas_collection: {
    label: "Landfill Gas Collection?",
    section: "waste",
    options: ["Yes", "No"],
  },
  gccs_collection_efficiency: {
    label: "Gas Collection Efficiency (0–1)",
    section: "waste",
  },
  has_cover: { label: "Covered?", section: "waste", options: ["Yes", "No"] },
};

/**
 * Detail-page sections, in display order. Each lists the FIELD_META keys
 * whose `section` matches, so adding a field to FIELD_META is enough to show it.
 */
export const FIELD_SECTIONS = [
  { key: "identity", title: "Identity and location" },
  { key: "operations", title: "Operations" },
  { key: "waste", title: "Waste and emissions" },
].map((section) => ({
  ...section,
  fields: Object.entries(FIELD_META)
    .filter(([, v]) => v.section === section.key)
    .map(([k]) => k),
}));

/**
 * Fields always shown side by side in the Merge Review source comparison.
 * Order is display order.
 */
export const MERGE_COMPARISON_CORE_FIELDS = [
  "name",
  "country",
  "latitude",
  "longitude",
  "operator",
];

/**
 * Attributes reviewers weigh most heavily when judging a merge candidate.
 * Shown first in the "Other attributes" accordion so they do not have to be
 * scanned for. Order is display order.
 */
const MERGE_COMPARISON_LEAD_OTHER_FIELDS = ["facility_type", "facility_status"];

/**
 * Remaining fields for the collapsed "Other attributes" accordion.
 * The lead fields come first; the rest keep FIELD_META order.
 */
export const MERGE_COMPARISON_OTHER_FIELDS = [
  ...MERGE_COMPARISON_LEAD_OTHER_FIELDS,
  ...Object.keys(FIELD_META).filter(
    (key) =>
      !MERGE_COMPARISON_CORE_FIELDS.includes(key) &&
      !MERGE_COMPARISON_LEAD_OTHER_FIELDS.includes(key),
  ),
];

export const AI_SUGGESTION_FIELDS = [
  "operator",
  "owner",
  "facility_type",
  "facility_status",
  "opening_year",
  "closing_year",
  "has_landfill_gas_collection",
  "has_cover",
];
