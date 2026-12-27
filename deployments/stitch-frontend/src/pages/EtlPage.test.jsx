import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useAuth0 } from "@auth0/auth0-react";
import EtlPage from "./EtlPage";
import { IMPORTED_SOURCES } from "../constants/importedSources";
import {
  INTERNAL_SOURCES,
  SOURCES,
  SOURCE_LABELS,
} from "../constants/sourceMeta";
import { useHasPermission } from "../hooks/usePermissions";
import { useMetrics } from "../hooks/useResources";
import { auth0TestDefaults, renderWithQueryClient } from "../test/utils";

vi.mock("../hooks/useResources");
vi.mock("../hooks/usePermissions");

function getPanel(title) {
  return screen.getByRole("heading", { name: title }).closest("section");
}

describe("EtlPage", () => {
  let getAccessTokenSilently;
  let refetchMetrics;

  beforeEach(() => {
    getAccessTokenSilently = vi.fn().mockResolvedValue("test-access-token");
    vi.mocked(useAuth0).mockReturnValue({
      ...auth0TestDefaults,
      getAccessTokenSilently,
    });
    refetchMetrics = vi.fn();
    vi.mocked(useMetrics).mockReturnValue({ refetch: refetchMetrics });
    vi.mocked(useHasPermission).mockReturnValue(true);
  });

  it("shows how many sources there are, and each one's record count", () => {
    vi.mocked(useMetrics).mockReturnValue({
      data: {
        all_sources: {
          sources: [
            { source: "gem", record_count: 2480 },
            { source: "tx", record_count: 19913 },
            { source: "wv", record_count: 0 },
          ],
        },
      },
    });
    renderWithQueryClient(<EtlPage />);

    for (const name of [
      "Data sources (3)",
      "GEM (2,480)",
      "Texas Railroad Commission (19,913)",
      "West Virginia WVGES (0)",
    ]) {
      expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    }
  });

  it("links a record count to the resources that use the source", () => {
    vi.mocked(useMetrics).mockReturnValue({
      data: {
        all_sources: {
          sources: [
            { source: "gem", record_count: 2480 },
            { source: "tx", record_count: 19913 },
            { source: "wv", record_count: 0 },
          ],
        },
      },
    });
    renderWithQueryClient(<EtlPage />);

    expect(screen.getByRole("link", { name: "2,480" })).toHaveAttribute(
      "href",
      "/?page_size=100&source=gem",
    );
    expect(screen.getByRole("link", { name: "19,913" })).toHaveAttribute(
      "href",
      "/?page_size=100&source=tx",
    );
    expect(screen.queryByRole("link", { name: "0" })).not.toBeInTheDocument();
  });

  it("says how recent each source is and whether it has production data", () => {
    vi.mocked(useMetrics).mockReturnValue({
      data: {
        all_sources: {
          sources: [
            {
              source: "tx",
              record_count: 19913,
              last_imported_at: "2026-12-26T12:00:00Z",
              source_updated_on: "2026-12-20",
              production_reported: "monthly",
            },
            {
              source: "wy",
              record_count: 1380,
              last_imported_at: "2026-12-26T12:00:00Z",
              source_updated_on: "2025-03-25",
              production_reported: null,
            },
            { source: "wv", record_count: 0, last_imported_at: null },
          ],
        },
      },
    });
    renderWithQueryClient(<EtlPage />);

    const texas = getPanel("Texas Railroad Commission (19,913)");
    expect(texas).toHaveTextContent("Last updated: December 20, 2026");
    expect(texas).toHaveTextContent("Imported: December 26, 2026");
    expect(texas).toHaveTextContent("Production data available (monthly)");
    expect(getPanel("Norway")).toHaveTextContent(
      "Production data available (monthly)",
    );

    const wyoming = getPanel("Wyoming State Geological Survey (1,380)");
    expect(wyoming).toHaveTextContent("Last updated: March 25, 2025");
    expect(wyoming).not.toHaveTextContent("Production data");

    const westVirginia = getPanel("West Virginia WVGES (0)");
    expect(westVirginia).not.toHaveTextContent("Last updated:");
    expect(westVirginia).not.toHaveTextContent("Imported:");
  });

  it("keeps the page usable when the counts can't be loaded", () => {
    vi.mocked(useMetrics).mockReturnValue({
      isError: true,
      refetch: refetchMetrics,
    });
    renderWithQueryClient(<EtlPage />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "The record counts couldn't be loaded.",
    );
    expect(screen.getByRole("heading", { name: "GEM" })).toBeInTheDocument();
  });

  it("renders a panel for each ETL pipeline", () => {
    renderWithQueryClient(<EtlPage />);

    expect(screen.getByRole("heading", { name: "GEM" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "WoodMac" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "CCR" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "BC" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Alberta" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Norway" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Start run" })).toHaveLength(
      6,
    );
    expect(
      screen.getAllByRole("button", { name: "Refresh status" }),
    ).toHaveLength(6);
  });

  it("names the page and explains both kinds of source", () => {
    renderWithQueryClient(<EtlPage />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Data sources" }),
    ).toBeInTheDocument();
    expect(document.title).toContain("Data sources");
    expect(
      screen.getByRole("heading", { name: "Pipeline runs" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Imported through the API" }),
    ).toBeInTheDocument();
  });

  it.each(IMPORTED_SOURCES)(
    "shows an information-only card for $source",
    ({ source, publisher, recordDescription, dataUrl }) => {
      const fetchMock = vi.spyOn(globalThis, "fetch");
      renderWithQueryClient(<EtlPage />);

      const card = within(getPanel(SOURCE_LABELS[source]));
      // Wyoming's publisher is also its card title, so match the detail only.
      expect(card.getByText(publisher, { selector: "dd" })).toBeInTheDocument();
      expect(card.getByText(recordDescription)).toBeInTheDocument();
      expect(card.getByRole("link")).toHaveAttribute("href", dataUrl);
      expect(card.queryByRole("button")).not.toBeInTheDocument();
      expect(fetchMock).not.toHaveBeenCalled();
    },
  );

  it("has a card for every external source", () => {
    const pipelineSources = ["gem", "wm", "ccr", "bc", "alb", "nor"];
    const importedSources = IMPORTED_SOURCES.map(({ source }) => source);

    expect(
      [...pipelineSources, ...INTERNAL_SOURCES, ...importedSources].sort(),
    ).toEqual([...SOURCES].sort());
  });

  describe("opened from a link to one source", () => {
    let scrollIntoView;

    beforeEach(() => {
      // jsdom has no scrollIntoView.
      scrollIntoView = vi.fn();
      Element.prototype.scrollIntoView = scrollIntoView;
    });

    afterEach(() => {
      delete Element.prototype.scrollIntoView;
    });

    it.each([
      ["gem", "GEM"],
      ["tx", "Texas Railroad Commission"],
    ])("goes to the %s card", (source, title) => {
      renderWithQueryClient(<EtlPage />, {
        initialEntries: [`/sources#${source}`],
      });

      expect(scrollIntoView).toHaveBeenCalledTimes(1);
      expect(scrollIntoView.mock.contexts[0]).toBe(getPanel(title));
      expect(getPanel(title)).toHaveFocus();
    });

    it("waits for the metrics, which make the cards taller", () => {
      vi.mocked(useMetrics).mockReturnValue({ isLoading: true });
      renderWithQueryClient(<EtlPage />, {
        initialEntries: ["/sources#tx"],
      });

      expect(scrollIntoView).not.toHaveBeenCalled();
    });

    it.each(["/sources", "/sources#unknown"])(
      "stays at the top for %s",
      (url) => {
        renderWithQueryClient(<EtlPage />, { initialEntries: [url] });

        expect(scrollIntoView).not.toHaveBeenCalled();
      },
    );
  });

  it("starts a GEM run with an authenticated token and shows the returned state", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      status: 202,
      text: async () =>
        JSON.stringify({
          job_id: "job-123",
          state: "running",
          started_at: "2026-06-11T10:00:00Z",
          initiated_by: "Test User",
        }),
    });

    renderWithQueryClient(<EtlPage />);

    const gemPanel = getPanel("GEM");
    await userEvent.click(
      within(gemPanel).getByRole("button", { name: "Start run" }),
    );

    await waitFor(() => {
      expect(within(gemPanel).getAllByText("running").length).toBeGreaterThan(
        0,
      );
    });

    expect(getAccessTokenSilently).toHaveBeenCalledWith({
      authorizationParams: { audience: "https://stitch-api.local" },
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8100/api/v1/etl/gem/start",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer test-access-token",
        }),
      }),
    );
  });

  it("starts a CCR run against the ccr ETL endpoint", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      status: 202,
      text: async () =>
        JSON.stringify({
          job_id: "job-456",
          state: "running",
          started_at: "2026-06-11T10:00:00Z",
          initiated_by: "Test User",
        }),
    });

    renderWithQueryClient(<EtlPage />);

    const ccrPanel = getPanel("CCR");
    await userEvent.click(
      within(ccrPanel).getByRole("button", { name: "Start run" }),
    );

    await waitFor(() => {
      expect(within(ccrPanel).getAllByText("running").length).toBeGreaterThan(
        0,
      );
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8100/api/v1/etl/ccr/start",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer test-access-token",
        }),
      }),
    );
  });

  it("starts a BC run against the bc ETL endpoint", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      status: 202,
      text: async () =>
        JSON.stringify({
          job_id: "job-bc",
          state: "running",
          started_at: "2026-06-11T10:00:00Z",
          initiated_by: "Test User",
        }),
    });

    renderWithQueryClient(<EtlPage />);

    const bcPanel = getPanel("BC");
    await userEvent.click(
      within(bcPanel).getByRole("button", { name: "Start run" }),
    );

    await waitFor(() => {
      expect(within(bcPanel).getAllByText("running").length).toBeGreaterThan(0);
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8100/api/v1/etl/bc/start",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer test-access-token",
        }),
      }),
    );
  });

  it("starts an Alberta run against the alb ETL endpoint", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      status: 202,
      text: async () =>
        JSON.stringify({
          job_id: "job-alb",
          state: "running",
          started_at: "2026-06-11T10:00:00Z",
          initiated_by: "Test User",
        }),
    });

    renderWithQueryClient(<EtlPage />);

    const albPanel = getPanel("Alberta");
    await userEvent.click(
      within(albPanel).getByRole("button", { name: "Start run" }),
    );

    await waitFor(() => {
      expect(within(albPanel).getAllByText("running").length).toBeGreaterThan(
        0,
      );
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8100/api/v1/etl/alb/start",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer test-access-token",
        }),
      }),
    );
  });

  it("starts a Norway run against the nor ETL endpoint", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      status: 202,
      text: async () =>
        JSON.stringify({
          job_id: "job-nor",
          state: "running",
          started_at: "2026-06-11T10:00:00Z",
          initiated_by: "Test User",
        }),
    });

    renderWithQueryClient(<EtlPage />);

    const norPanel = getPanel("Norway");
    await userEvent.click(
      within(norPanel).getByRole("button", { name: "Start run" }),
    );

    await waitFor(() => {
      expect(within(norPanel).getAllByText("running").length).toBeGreaterThan(
        0,
      );
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8100/api/v1/etl/nor/start",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          Authorization: "Bearer test-access-token",
        }),
      }),
    );
  });

  it("surfaces a friendly message when a run is already in progress (409)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 409,
      text: async () => JSON.stringify({ detail: "A run is already active" }),
    });

    renderWithQueryClient(<EtlPage />);

    const woodmacPanel = getPanel("WoodMac");
    await userEvent.click(
      within(woodmacPanel).getByRole("button", { name: "Start run" }),
    );

    await waitFor(() => {
      expect(
        within(woodmacPanel).getByText(
          "A run is already in progress — refresh status to check.",
        ),
      ).toBeInTheDocument();
    });
  });

  it("refreshes status via an unauthenticated GET", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      status: 200,
      text: async () =>
        JSON.stringify({
          job_id: "job-789",
          state: "succeeded",
          started_at: "2026-06-11T10:00:00Z",
          finished_at: "2026-06-11T10:05:00Z",
          result: { payloads_posted: 42 },
        }),
    });

    renderWithQueryClient(<EtlPage />);

    const woodmacPanel = getPanel("WoodMac");
    await userEvent.click(
      within(woodmacPanel).getByRole("button", { name: "Refresh status" }),
    );

    await waitFor(() => {
      expect(
        within(woodmacPanel).getAllByText("succeeded").length,
      ).toBeGreaterThan(0);
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8100/api/v1/etl/wm/status",
    );
    expect(refetchMetrics).toHaveBeenCalledOnce();
  });
});
