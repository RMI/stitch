import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import MetricsPage from "./MetricsPage";
import { useHasPermission } from "../hooks/usePermissions";
import { useMergeCandidates, useMetrics } from "../hooks/useResources";
import { renderWithQueryClient } from "../test/utils";

vi.mock("../hooks/useResources");
vi.mock("../hooks/usePermissions");

function source(key, records, resources, matched) {
  return {
    source: key,
    record_count: records,
    resource_count: resources,
    multi_source_resource_count: matched,
  };
}

const METRICS = {
  all_sources: {
    resource_count: 77412,
    multi_source_resource_count: 3789,
    sources: [
      source("wm", 37349, 37346, 2770),
      source("gem", 7673, 7126, 3116),
      source("ccr", 1321, 1321, 607),
      source("rmi", 12, 12, 12),
      source("wv", 0, 0, 0),
    ],
    top_countries: [
      { country: "USA", resource_count: 38790 },
      { country: "NOR", resource_count: 142 },
    ],
  },
  public_sources: {
    resource_count: 41784,
    multi_source_resource_count: 1226,
    sources: [source("gem", 7673, 7126, 1226), source("wv", 0, 0, 0)],
    top_countries: [{ country: "USA", resource_count: 34000 }],
  },
};

function rowText(name) {
  const row = screen.getByRole("rowheader", { name }).closest("tr");
  return within(row)
    .getAllByRole("cell")
    .map((cell) => cell.textContent);
}

describe("MetricsPage", () => {
  beforeEach(() => {
    vi.mocked(useMetrics).mockReturnValue({ data: METRICS });
    vi.mocked(useHasPermission).mockReturnValue(true);
    vi.mocked(useMergeCandidates).mockReturnValue({
      data: { status_counts: { PENDING: 393, APPROVED: 4194, DENIED: 2 } },
    });
  });

  it("shows totals, sources and countries for all sources first", () => {
    renderWithQueryClient(<MetricsPage />);

    expect(screen.getByRole("button", { name: "All sources" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText("77,412")).toBeInTheDocument();
    expect(screen.getByText("4.9%")).toBeInTheDocument();
    expect(rowText("GEM")).toEqual(["7,673", "43.7%"]);
    expect(rowText("West Virginia WVGES")).toEqual(["0", "–"]);
    expect(rowText("United States")).toEqual(["1", "38,790"]);
    expect(
      screen.getByText(/leaves out Woodmac and C&C Reservoirs/),
    ).toBeInTheDocument();
  });

  it("switches every number to only public sources", async () => {
    renderWithQueryClient(<MetricsPage />);

    await userEvent.click(
      screen.getByRole("button", { name: "Only public sources" }),
    );

    expect(screen.getByText("41,784")).toBeInTheDocument();
    expect(screen.getByText("2.9%")).toBeInTheDocument();
    expect(rowText("GEM")).toEqual(["7,673", "17.2%"]);
    expect(rowText("United States")).toEqual(["1", "34,000"]);
    expect(
      screen.queryByRole("rowheader", { name: "Woodmac" }),
    ).not.toBeInTheDocument();
  });

  it("links each country to its filtered resources list", () => {
    renderWithQueryClient(<MetricsPage />);

    expect(screen.getByRole("link", { name: "Norway" })).toHaveAttribute(
      "href",
      "/?country=NOR",
    );
  });

  it("links each source to its card on the Data sources page", () => {
    renderWithQueryClient(<MetricsPage />);

    expect(screen.getByRole("link", { name: "GEM" })).toHaveAttribute(
      "href",
      "/sources#gem",
    );
    expect(
      screen.getByRole("link", { name: "West Virginia WVGES" }),
    ).toHaveAttribute("href", "/sources#wv");
    // Stitch's own source has no card.
    expect(screen.getByRole("rowheader", { name: "RMI" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "RMI" })).not.toBeInTheDocument();
  });

  it("links each record count to the resources that use the source", () => {
    renderWithQueryClient(<MetricsPage />);

    expect(screen.getByRole("link", { name: "7,673" })).toHaveAttribute(
      "href",
      "/?page_size=100&source=gem",
    );
    expect(screen.queryByRole("link", { name: "0" })).not.toBeInTheDocument();
  });

  it("doesn't list the resources of a source the viewer can't read", () => {
    vi.mocked(useHasPermission).mockImplementation(
      (permission) => permission !== "source:read:wm",
    );
    renderWithQueryClient(<MetricsPage />);

    expect(screen.getByRole("link", { name: "7,673" })).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "37,349" }),
    ).not.toBeInTheDocument();
    // They can still read about it.
    expect(screen.getByRole("link", { name: "Woodmac" })).toBeInTheDocument();
  });

  it("shows merge review progress to people who can see merge review", () => {
    renderWithQueryClient(<MetricsPage />);

    expect(useHasPermission).toHaveBeenCalledWith("merge-candidate:read");
    expect(screen.getByText("393")).toBeInTheDocument();
    expect(screen.getByText("4,194")).toBeInTheDocument();
  });

  it("hides merge review progress from everyone else", () => {
    vi.mocked(useHasPermission).mockReturnValue(false);
    renderWithQueryClient(<MetricsPage />);

    expect(screen.queryByText("Merge review progress")).not.toBeInTheDocument();
    expect(useMergeCandidates).not.toHaveBeenCalled();
  });

  it("says so when the metrics can't be loaded", () => {
    vi.mocked(useMetrics).mockReturnValue({ data: undefined, isError: true });
    renderWithQueryClient(<MetricsPage />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "The metrics couldn't be loaded.",
    );
  });
});
