import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuthenticatedQuery } from "./useAuthenticatedQuery";
import { useAuthenticatedMutation } from "./useAuthenticatedMutation";
import { useConfig } from "../config/useConfig";
import {
  resourceQueries,
  DEFAULT_PAGE_SIZE,
  DEFAULT_PAGE,
} from "../queries/resources";
import {
  createMergeCandidate,
  createSourceForResource,
  reviewMergeCandidate,
} from "../queries/api";
import mockResources from "../mockData/og_field_resources.json";
import { FILTER_FIELDS, isMatchAll } from "../config/filters";
import {
  getResourceField,
  normalizeResourceListItem,
} from "../utils/resourceDisplay";

const USE_MOCK_DATA = import.meta.env.VITE_USE_MOCK_DATA === "true";
const MOCK_RESOURCE_ITEMS = mockResources.map(normalizeResourceListItem);

// Mock hooks never call the real API, but still need the exact queryKey a
// real hook would use (so cache invalidation reaches them too). Building
// that key means calling the real resourceQueries factory; the config it
// closes over is never read, since queryFn is always overridden below.
const UNUSED_MOCK_CONFIG = {};

// A field you've selected in offers every value, so you can widen the choice.
// When all of them must match, adding a value can only narrow it, so the field
// offers just the values that still have results, plus the selected ones so
// they can always be unticked.
export function mergeFilterOptions(filtered, unfiltered, filters) {
  if (!filtered || !unfiltered) return filtered;

  const merged = { ...filtered };
  for (const field of FILTER_FIELDS) {
    const selected = filters[field.key];
    if (!selected?.length) continue;
    merged[field.key] = isMatchAll(filters, field)
      ? [...new Set([...(filtered[field.key] ?? []), ...selected])]
      : unfiltered[field.key];
  }
  return merged;
}

//--------------------------------
// Real Implementations
//--------------------------------
function useResourcesReal(
  endpoint = "resources",
  {
    page = DEFAULT_PAGE,
    page_size = DEFAULT_PAGE_SIZE,
    enabled = true,
    filters = {},
    q,
    sort_by,
    sort_order,
  } = {},
) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.list(
      config,
      endpoint,
      page,
      page_size,
      filters,
      q,
      sort_by,
      sort_order,
    ),
    enabled,
  });
}

function useResourceFilterOptionsReal(
  endpoint = "resources",
  { filters = {}, q, enabled = true } = {},
) {
  const config = useConfig();
  const filtered = useAuthenticatedQuery({
    ...resourceQueries.filterOptions(config, endpoint, filters, q),
    enabled,
  });
  const unfiltered = useAuthenticatedQuery({
    ...resourceQueries.filterOptions(config, endpoint),
    enabled,
  });

  return {
    ...filtered,
    data: mergeFilterOptions(filtered.data, unfiltered.data, filters),
  };
}

function useResourceReal(endpoint = "resources", id, enabled = true) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.view(config, endpoint, id),
    enabled: enabled && id != null,
  });
}

function useResourceDetailReal(endpoint = "resources", id, enabled = true) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.detail(config, endpoint, id),
    enabled: enabled && id != null,
  });
}

function useSourceDetailReal(
  endpoint = "oil-gas-fields/sources",
  id,
  enabled = true,
) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.detail(config, endpoint, id),
    enabled: enabled && id != null,
  });
}

function useFieldSourceValuesReal(
  endpoint = "oil-gas-fields",
  id,
  field,
  enabled = true,
) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.fieldSources(config, endpoint, id, field),
    enabled: enabled && Boolean(field) && Number.isFinite(id),
  });
}

function useMergeCandidatesReal(
  endpoint = "oil-gas-fields",
  params = {},
  enabled = true,
) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.mergeCandidates(config, endpoint, params),
    enabled,
  });
}

function useMergeCandidateReal(
  endpoint = "oil-gas-fields",
  id,
  enabled = true,
) {
  const config = useConfig();
  return useAuthenticatedQuery({
    ...resourceQueries.mergeCandidate(config, endpoint, id),
    enabled: enabled && id != null,
  });
}

//--------------------------------
// Mock Implementations
//--------------------------------
function getMockFilterValues(resource, key) {
  const values =
    key === "source" ? resource.sources : [getResourceField(resource, key)];
  return values.filter((value) => value != null && value !== "").map(String);
}

function applyMockFilters(resources, filters = {}) {
  return resources.filter((resource) =>
    FILTER_FIELDS.every((field) => {
      const selected = filters[field.key];
      if (!selected?.length) return true;

      const values = getMockFilterValues(resource, field.key);
      const matches = (value) => values.includes(String(value));
      return isMatchAll(filters, field)
        ? selected.every(matches)
        : selected.some(matches);
    }),
  );
}

function compareResourceIds(aId, bId) {
  if (aId == null && bId == null) return 0;
  if (aId == null) return 1;
  if (bId == null) return -1;

  return String(aId).localeCompare(String(bId), undefined, {
    numeric: true,
    sensitivity: "base",
  });
}

function compareMockResources(a, b, field, sortOrder = "asc") {
  const aValue = getResourceField(a, field);
  const bValue = getResourceField(b, field);
  const direction = sortOrder === "desc" ? -1 : 1;

  if (aValue == null && bValue == null) return compareResourceIds(a.id, b.id);
  if (aValue == null) return 1;
  if (bValue == null) return -1;

  if (typeof aValue === "number" && typeof bValue === "number") {
    return (aValue - bValue) * direction;
  }

  return String(aValue).localeCompare(String(bValue)) * direction;
}

const MOCK_SEARCH_FIELDS = [
  "name",
  "name_local",
  "basin",
  "state_province",
  "region",
];

function applyMockSearch(resources, q) {
  const term = q?.trim().toLowerCase();
  if (!term) return resources;

  return resources.filter((resource) =>
    MOCK_SEARCH_FIELDS.some((field) => {
      const value = getResourceField(resource, field);
      return value != null && String(value).toLowerCase().includes(term);
    }),
  );
}

function getMockResourcePage({
  page = DEFAULT_PAGE,
  page_size = DEFAULT_PAGE_SIZE,
  filters = {},
  q,
  sort_by,
  sort_order,
}) {
  const searched = applyMockSearch(MOCK_RESOURCE_ITEMS, q);
  const filtered = applyMockFilters(searched, filters);
  const sorted = sort_by
    ? [...filtered].sort((a, b) =>
        compareMockResources(a, b, sort_by, sort_order),
      )
    : filtered;
  const start = (page - 1) * page_size;
  const items = sorted.slice(start, start + page_size);

  return {
    items,
    total_count: sorted.length,
    page,
    page_size,
    total_pages: Math.ceil(sorted.length / page_size),
  };
}

function getMockFilterOptions({ filters = {}, q } = {}) {
  const matching = applyMockFilters(
    applyMockSearch(MOCK_RESOURCE_ITEMS, q),
    filters,
  );

  return Object.fromEntries(
    FILTER_FIELDS.map(({ key: field }) => [
      field,
      Array.from(
        new Set(
          matching.flatMap((resource) => getMockFilterValues(resource, field)),
        ),
      ).sort((a, b) => a.localeCompare(b)),
    ]),
  );
}

function useResourcesMock(
  endpoint = "resources",
  {
    page = DEFAULT_PAGE,
    page_size = DEFAULT_PAGE_SIZE,
    enabled = true,
    filters = {},
    q,
    sort_by,
    sort_order,
  } = {},
) {
  return useQuery({
    ...resourceQueries.list(
      UNUSED_MOCK_CONFIG,
      endpoint,
      page,
      page_size,
      filters,
      q,
      sort_by,
      sort_order,
    ),
    queryFn: () =>
      Promise.resolve(
        getMockResourcePage({
          page,
          page_size,
          filters,
          q,
          sort_by,
          sort_order,
        }),
      ),
    enabled,
  });
}

function useResourceFilterOptionsMock(
  endpoint = "resources",
  { filters = {}, q, enabled = true } = {},
) {
  const filtered = useQuery({
    ...resourceQueries.filterOptions(UNUSED_MOCK_CONFIG, endpoint, filters, q),
    queryFn: () => Promise.resolve(getMockFilterOptions({ filters, q })),
    enabled,
  });
  const unfiltered = useQuery({
    ...resourceQueries.filterOptions(UNUSED_MOCK_CONFIG, endpoint),
    queryFn: () => Promise.resolve(getMockFilterOptions()),
    enabled,
  });

  return {
    ...filtered,
    data: mergeFilterOptions(filtered.data, unfiltered.data, filters),
  };
}

function useResourceMock(endpoint = "resources", id, enabled = true) {
  return useQuery({
    ...resourceQueries.view(UNUSED_MOCK_CONFIG, endpoint, id),
    queryFn: () =>
      Promise.resolve(mockResources.find((r) => r.id === id) ?? null),
    enabled: enabled && id != null,
  });
}

function useResourceDetailMock(endpoint = "resources", id, enabled = true) {
  return useQuery({
    ...resourceQueries.detail(UNUSED_MOCK_CONFIG, endpoint, id),
    queryFn: () =>
      Promise.resolve(mockResources.find((r) => r.id === id) ?? null),
    enabled: enabled && id != null,
  });
}

function useSourceDetailMock(
  endpoint = "oil-gas-fields/sources",
  id,
  enabled = true,
) {
  return useQuery({
    ...resourceQueries.detail(UNUSED_MOCK_CONFIG, endpoint, id),
    queryFn: () => Promise.resolve(null),
    enabled: enabled && id != null,
  });
}

function useFieldSourceValuesMock(
  endpoint = "oil-gas-fields",
  id,
  field,
  enabled = true,
) {
  // Mock mode has no backend; the panel degrades to an empty state, matching
  // useSourceDetailMock. Real behavior is exercised against the API. Guard `id`
  // the same way the real hook does so the query key stays stable.
  return useQuery({
    ...resourceQueries.fieldSources(UNUSED_MOCK_CONFIG, endpoint, id, field),
    queryFn: () => Promise.resolve([]),
    enabled: enabled && Boolean(field) && Number.isFinite(id),
  });
}

function useMergeCandidatesMock(
  endpoint = "oil-gas-fields",
  params = {},
  enabled = true,
) {
  const page = params.page ?? 1;
  const page_size = params.page_size ?? 50;
  return useQuery({
    ...resourceQueries.mergeCandidates(UNUSED_MOCK_CONFIG, endpoint, params),
    queryFn: () =>
      Promise.resolve({
        items: [],
        total_count: 0,
        page,
        page_size,
        total_pages: 0,
        status_counts: { PENDING: 0, APPROVED: 0, DENIED: 0 },
      }),
    enabled,
  });
}

function useMergeCandidateMock(
  endpoint = "oil-gas-fields",
  id,
  enabled = true,
) {
  return useQuery({
    ...resourceQueries.mergeCandidate(UNUSED_MOCK_CONFIG, endpoint, id),
    queryFn: () => Promise.resolve(null),
    enabled: enabled && id != null,
  });
}

//--------------------------------
// Mutations
//--------------------------------
// Mutations always hit the real API (mock mode hides the write affordances
// behind permissions), so there are no mock variants. Each one invalidates
// every cached query under the endpoint on success — lists, details, views,
// field-sources, filter-options, and merge-candidates all share the
// `[endpoint]` key prefix — so any save refreshes whatever is on screen.

export function useCreateSourceForResource(endpoint = "oil-gas-fields") {
  const config = useConfig();
  const queryClient = useQueryClient();
  return useAuthenticatedMutation({
    mutationFn: (fetcher, { resourceId, payload }) =>
      createSourceForResource(config, resourceId, payload, fetcher, endpoint),
    // Every resourceQueries key is prefixed by [endpoint] (enforced by
    // resources.test.js), so this one-segment key invalidates everything
    // cached for the endpoint — lists, details, views, field-sources,
    // filter-options, and merge-candidates.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [endpoint] }),
  });
}

export function useCreateMergeCandidate(endpoint = "oil-gas-fields") {
  const config = useConfig();
  const queryClient = useQueryClient();
  return useAuthenticatedMutation({
    mutationFn: (fetcher, resourceIds) =>
      createMergeCandidate(config, resourceIds, fetcher, endpoint),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [endpoint] }),
  });
}

export function useReviewMergeCandidate(endpoint = "oil-gas-fields") {
  const config = useConfig();
  const queryClient = useQueryClient();
  return useAuthenticatedMutation({
    mutationFn: (fetcher, { id, action, reviewNotes }) =>
      reviewMergeCandidate(config, id, action, fetcher, endpoint, reviewNotes),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [endpoint] }),
  });
}

// Export one implementation based on the compile-time flag. Assign at module level
export const useResources = USE_MOCK_DATA ? useResourcesMock : useResourcesReal;
export const useResourceFilterOptions = USE_MOCK_DATA
  ? useResourceFilterOptionsMock
  : useResourceFilterOptionsReal;
export const useResource = USE_MOCK_DATA ? useResourceMock : useResourceReal;
export const useResourceDetail = USE_MOCK_DATA
  ? useResourceDetailMock
  : useResourceDetailReal;
export const useSourceDetail = USE_MOCK_DATA
  ? useSourceDetailMock
  : useSourceDetailReal;
export const useFieldSourceValues = USE_MOCK_DATA
  ? useFieldSourceValuesMock
  : useFieldSourceValuesReal;
export const useMergeCandidates = USE_MOCK_DATA
  ? useMergeCandidatesMock
  : useMergeCandidatesReal;
export const useMergeCandidate = USE_MOCK_DATA
  ? useMergeCandidateMock
  : useMergeCandidateReal;
