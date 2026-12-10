import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useAuth0 } from "@auth0/auth0-react";
import EntityLinkagePage from "./EntityLinkagePage";
import { auth0TestDefaults, renderWithQueryClient } from "../test/utils";

const MERGES_URL = "http://localhost:8000/api/v2/oil-gas-fields/merges";

const SUGGEST_RESPONSE = {
  groups: [
    [101, 102],
    [203, 204, 205],
  ],
  already_queued: 1,
};

const CREATE_RESPONSE = {
  created: [{ id: 1 }, { id: 2 }],
  skipped: [],
};

function jsonResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  };
}

describe("EntityLinkagePage", () => {
  let getAccessTokenSilently;

  beforeEach(() => {
    getAccessTokenSilently = vi.fn().mockResolvedValue("test-access-token");
    vi.mocked(useAuth0).mockReturnValue({
      ...auth0TestDefaults,
      getAccessTokenSilently,
    });
  });

  it("fetches suggestions, then queues them with the user's token", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse(200, SUGGEST_RESPONSE))
      .mockResolvedValueOnce(jsonResponse(200, CREATE_RESPONSE));

    renderWithQueryClient(<EntityLinkagePage />);

    await userEvent.click(screen.getByRole("button", { name: "Start run" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledTimes(2);
    });

    expect(getAccessTokenSilently).toHaveBeenCalledWith({
      authorizationParams: { audience: "https://stitch-api.local" },
    });
    const auth = { Authorization: "Bearer test-access-token" };
    expect(fetchMock).toHaveBeenNthCalledWith(1, `${MERGES_URL}/suggest`, {
      headers: auth,
    });
    expect(fetchMock).toHaveBeenNthCalledWith(2, MERGES_URL, {
      method: "POST",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify([
        { resource_ids: [101, 102] },
        { resource_ids: [203, 204, 205] },
      ]),
    });
  });

  it("only fetches suggestions on a dry run", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, SUGGEST_RESPONSE));

    renderWithQueryClient(<EntityLinkagePage />);

    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Start run" }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Match groups" }),
      ).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("renders match groups from the response", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse(200, SUGGEST_RESPONSE))
      .mockResolvedValueOnce(jsonResponse(200, CREATE_RESPONSE));

    renderWithQueryClient(<EntityLinkagePage />);

    await userEvent.click(screen.getByRole("button", { name: "Start run" }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Match groups" }),
      ).toBeInTheDocument();
    });

    expect(screen.getByText("2 groups")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Match group 1" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Resource 101")).toBeInTheDocument();
    expect(screen.getByText("Resource 205")).toBeInTheDocument();
  });

  it("surfaces the status code when the request is rejected", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(403, {
        detail: "Missing permission: merge-candidate:create",
      }),
    );

    renderWithQueryClient(<EntityLinkagePage />);

    await userEvent.click(screen.getByRole("button", { name: "Start run" }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Run error" }),
      ).toBeInTheDocument();
    });

    expect(
      screen.getByText(/Missing permission: merge-candidate:create/),
    ).toBeInTheDocument();
  });
});
