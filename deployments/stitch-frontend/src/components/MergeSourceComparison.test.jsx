import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import MergeSourceComparison from "./MergeSourceComparison";
import { MERGE_COMPARISON_CORE_FIELDS } from "../constants/fieldMeta";

const RESOURCE_IDS = [101, 102];

function val(resourceId, value, priority) {
  return {
    source: "osm",
    source_id: priority + 1,
    value,
    priority,
    resource_id: resourceId,
  };
}

// Statuses come verbatim from the backend; the component must not re-derive
// them. "country" encodes the deliberate semantics change: case-different
// strings are now "different".
const compare = [
  {
    field: "name",
    status: "match",
    values: [val(101, "Burgan", 0), val(102, "Burgan", 1)],
  },
  {
    field: "country",
    status: "different",
    values: [val(101, "Kuwait", 0), val(102, "kuwait", 1)],
  },
  {
    field: "latitude",
    status: "match",
    values: [val(101, 29.1, 0), val(102, 29.1, 1)],
  },
  {
    field: "operator",
    status: "different",
    values: [val(101, "Arabian", 0)],
  },
  { field: "longitude", status: "match", values: [] },
  {
    field: "opening_year",
    status: "match",
    values: [val(101, 1938, 0), val(102, 1938, 1)],
  },
];

function renderComparison(props = {}) {
  return render(
    <MergeSourceComparison
      resourceIds={RESOURCE_IDS}
      compare={compare}
      isLoading={false}
      isError={false}
      error={null}
      {...props}
    />,
  );
}

describe("MergeSourceComparison", () => {
  it("shows one column header per source resource", () => {
    renderComparison();

    expect(screen.getByText("Resource #101")).toBeInTheDocument();
    expect(screen.getByText("Resource #102")).toBeInTheDocument();
  });

  it("keeps headers and field labels in place while loading", () => {
    renderComparison({ compare: undefined, isLoading: true });

    expect(screen.getByText("Resource #101")).toBeInTheDocument();
    expect(screen.getByText("Resource #102")).toBeInTheDocument();
    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Country")).toBeInTheDocument();
    expect(screen.getByText("Latitude")).toBeInTheDocument();
    expect(screen.getByText("Longitude")).toBeInTheDocument();
    expect(screen.getByText("Operator")).toBeInTheDocument();
    // 5 core fields x 2 sources
    expect(screen.getAllByTestId("comparison-skeleton-cell")).toHaveLength(10);
    expect(screen.getByText("Loading comparison…")).toBeInTheDocument();
  });

  it("renders backend match status on every cell", () => {
    renderComparison();

    const row = screen.getByRole("group", { name: "Name" });
    expect(within(row).getAllByText("Match")).toHaveLength(2);
  });

  it("renders case-different strings as differing, per backend status", () => {
    renderComparison();

    const row = screen.getByRole("group", { name: "Country" });
    expect(within(row).getAllByText("Differs")).toHaveLength(2);
  });

  it("grays a cell whose resource has no value and keeps backend status on the rest", () => {
    renderComparison();

    const row = screen.getByRole("group", { name: "Operator" });
    expect(within(row).getAllByText("Differs")).toHaveLength(1);
    expect(within(row).getAllByText("No value")).toHaveLength(1);
    expect(within(row).getByText("—")).toBeInTheDocument();
  });

  it("renders rows with no values as neutral with no judgment", () => {
    renderComparison();

    const row = screen.getByRole("group", { name: "Longitude" });
    expect(within(row).getAllByText("No value")).toHaveLength(2);
    expect(within(row).queryByText("Match")).not.toBeInTheDocument();
    expect(within(row).queryByText("Differs")).not.toBeInTheDocument();
  });

  it("treats an empty string as a real value with a real status", () => {
    renderComparison({
      compare: [
        {
          field: "name",
          status: "match",
          values: [val(101, "", 0), val(102, "", 1)],
        },
      ],
    });

    const row = screen.getByRole("group", { name: "Name" });
    expect(within(row).getAllByText("Match")).toHaveLength(2);
    expect(within(row).queryByText("No value")).not.toBeInTheDocument();
    // Nothing visible to print, so the dash is display-only.
    expect(within(row).getAllByText("—")).toHaveLength(2);
  });

  it("hides other attributes until the accordion is expanded", async () => {
    const user = userEvent.setup();
    renderComparison();

    expect(
      screen.queryByRole("group", { name: "Opening Year" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByText("Other attributes (13)"));

    const row = screen.getByRole("group", { name: "Opening Year" });
    expect(within(row).getAllByText("Match")).toHaveLength(2);
  });

  it("shows the most decision-relevant other attributes first", async () => {
    const user = userEvent.setup();
    renderComparison();

    await user.click(screen.getByText(/Other attributes \(\d+\)/));

    const labels = screen
      .getAllByRole("group")
      .map((group) => group.getAttribute("aria-label"))
      .filter(Boolean);
    const coreLabelCount = MERGE_COMPARISON_CORE_FIELDS.length;

    expect(labels.slice(coreLabelCount, coreLabelCount + 2)).toEqual([
      "Facility Type",
      "Facility Status",
    ]);
  });

  it("shows a note when fewer than two resources", () => {
    renderComparison({ resourceIds: [101] });

    expect(
      screen.getByText(
        "At least two source resources are required to compare.",
      ),
    ).toBeInTheDocument();
  });

  it("surfaces detail load errors", () => {
    renderComparison({
      compare: undefined,
      isError: true,
      error: new Error("boom"),
    });

    expect(screen.getByText("boom")).toBeInTheDocument();
  });

  it("shows a fallback when no comparison is available", () => {
    renderComparison({ compare: undefined });

    expect(screen.getByText("No comparison available.")).toBeInTheDocument();
  });
});

describe("source mix per resource column", () => {
  // Detail views arrive in resourceIds order (one Promise.all), each with the
  // resource's per-field provenance -- the same data the Resource List's
  // "Data source mix" column uses.
  const sourceDetails = {
    data: [
      { provenance: { name: "osm", country: "osm", operator: "lmop" } },
      { provenance: { name: "ghgrp" } },
    ],
    isLoading: false,
    isError: false,
  };

  function columnMixes() {
    return screen.getAllByRole("group", { name: /^Data source mix/ });
  }

  it("shows each resource's own source mix at the top of its column", () => {
    renderComparison({ sourceDetails });

    const [first, second] = columnMixes();
    // Sources are listed in the app's fixed source order, as on the Resource
    // List, not by count.
    expect(first).toHaveAccessibleName(
      "Data source mix: EPA LMOP: 1 field (33%); OpenStreetMap: 2 fields (67%)",
    );
    expect(second).toHaveAccessibleName(
      "Data source mix: EPA GHGRP: 1 field (100%)",
    );
  });

  it("puts the source mix under the column heading, before any attribute row", () => {
    renderComparison({ sourceDetails });

    const heading = screen.getByText("Resource #101");
    const [firstMix] = columnMixes();
    const firstRow = screen.getByRole("group", { name: "Name" });
    expect(
      heading.compareDocumentPosition(firstMix) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      firstMix.compareDocumentPosition(firstRow) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("shows a same-size placeholder per column while the source details load", () => {
    renderComparison({
      sourceDetails: { data: undefined, isLoading: true, isError: false },
    });

    expect(screen.getAllByTestId("source-mix-placeholder")).toHaveLength(2);
    expect(
      screen.queryByRole("group", { name: /^Data source mix/ }),
    ).not.toBeInTheDocument();
  });

  it("keeps the placeholder in the comparison's own loading state", () => {
    renderComparison({
      compare: undefined,
      isLoading: true,
      sourceDetails: { data: undefined, isLoading: true, isError: false },
    });

    expect(screen.getAllByTestId("source-mix-placeholder")).toHaveLength(2);
  });

  it("shows cached source mixes even while the comparison itself loads", () => {
    // The details can be cached before the comparison arrives (e.g. when
    // returning to a candidate). Showing them early costs no layout shift
    // (the placeholder is the same height). The loading layout is hidden from
    // screen readers, hence { hidden: true }.
    renderComparison({ compare: undefined, isLoading: true, sourceDetails });

    expect(
      screen.getAllByRole("group", { name: /^Data source mix/, hidden: true }),
    ).toHaveLength(2);
    expect(
      screen.queryByTestId("source-mix-placeholder"),
    ).not.toBeInTheDocument();
  });

  it('says "Source mix unavailable" when the source details fail to load', () => {
    renderComparison({
      sourceDetails: { data: undefined, isLoading: false, isError: true },
    });

    expect(screen.getAllByText("Source mix unavailable")).toHaveLength(2);
    // Not the misleading "No source data", which means the resource has none.
    expect(screen.queryByText("No source data")).not.toBeInTheDocument();
  });

  it("shows nothing extra when no source details are provided", () => {
    renderComparison();

    expect(
      screen.queryByRole("group", { name: /^Data source mix/ }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByTestId("source-mix-placeholder"),
    ).not.toBeInTheDocument();
  });
});
