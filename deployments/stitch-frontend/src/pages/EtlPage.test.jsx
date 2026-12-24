import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useAuth0 } from "@auth0/auth0-react";
import EtlPage from "./EtlPage";
import { IMPORTED_SOURCES } from "../constants/importedSources";
import { SOURCES, SOURCE_LABELS } from "../constants/sourceMeta";
import { useMetrics } from "../hooks/useResources";
import { auth0TestDefaults, renderWithQueryClient } from "../test/utils";

vi.mock("../hooks/useResources");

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
    const internalSources = ["rmi", "llm"];
    const importedSources = IMPORTED_SOURCES.map(({ source }) => source);

    expect(
      [...pipelineSources, ...internalSources, ...importedSources].sort(),
    ).toEqual([...SOURCES].sort());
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
