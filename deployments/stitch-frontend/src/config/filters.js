import { getCountryName } from "../constants/countries";
import { SOURCE_LABELS } from "../constants/sourceMeta";

// Add entries here to expose new filter dropdowns.
// `formatValue` (optional) maps the stored value to a display label; the raw
// value is still what gets sent to the API as the filter.
// `searchable` (optional) adds a type-to-filter box to the dropdown, for the
// long, open-ended lists; short fixed lists don't need one.
// `matchKey` (optional) is for a field a resource can have several values of. It
// adds an Any/All switch, and names the param that carries it: `["all"]` means a
// resource needs every selected value, and `[]` means any one will do.
export const FILTER_FIELDS = [
  {
    key: "country",
    label: "Country",
    formatValue: getCountryName,
    searchable: true,
  },
  { key: "region", label: "Region", searchable: true },
  { key: "state_province", label: "State/Province", searchable: true },
  { key: "basin", label: "Basin", searchable: true },
  { key: "field_status", label: "Field status" },
  { key: "primary_hydrocarbon_group", label: "Primary hydrocarbon group" },
  {
    key: "source",
    label: "Data sources",
    formatValue: (source) => SOURCE_LABELS[source] ?? source,
    searchable: true,
    matchKey: "source_match",
  },
];

export const FILTER_KEYS = FILTER_FIELDS.flatMap(({ key, matchKey }) =>
  matchKey ? [key, matchKey] : [key],
);

export const EMPTY_FILTERS = Object.fromEntries(
  FILTER_KEYS.map((key) => [key, []]),
);

/** Whether a resource needs every value selected for this field, not just one. */
export function isMatchAll(filters, { matchKey }) {
  return Boolean(matchKey) && filters[matchKey]?.length > 0;
}
