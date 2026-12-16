import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { createAuthenticatedFetcher } from "./api";
import { DEMO_HIDE_SOURCES_HEADER, setDemoAccess } from "./demoAccess";

describe("createAuthenticatedFetcher", () => {
  const config = {
    auth0: {
      audience: "https://stitch-api.local",
    },
  };
  let getAccessTokenSilently;
  let fetcher;

  beforeEach(() => {
    getAccessTokenSilently = vi.fn().mockResolvedValue("test-token");
    fetcher = createAuthenticatedFetcher(config, getAccessTokenSilently);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("attaches Bearer token to request", async () => {
    await fetcher("http://api.test/data");

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.get("Authorization")).toBe("Bearer test-token");
  });

  it("sends no demo header when every source is visible", async () => {
    setDemoAccess("all");
    await fetcher("http://api.test/data");

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.has(DEMO_HIDE_SOURCES_HEADER)).toBe(false);
  });

  it("sends the hidden sources for the chosen demo access", async () => {
    setDemoAccess("public");
    await fetcher("http://api.test/data");

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.get(DEMO_HIDE_SOURCES_HEADER)).toBe(
      "lmop,waste_atlas",
    );
    setDemoAccess("all");
  });

  it("passes audience to getAccessTokenSilently", async () => {
    await fetcher("http://api.test/data");

    expect(getAccessTokenSilently).toHaveBeenCalledWith({
      authorizationParams: { audience: "https://stitch-api.local" },
    });
  });

  it("preserves caller headers", async () => {
    await fetcher("http://api.test/data", {
      headers: { "Content-Type": "application/json" },
    });

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.get("Content-Type")).toBe("application/json");
    expect(options.headers.get("Authorization")).toBe("Bearer test-token");
  });

  it("overrides caller Authorization with token", async () => {
    await fetcher("http://api.test/data", {
      headers: { Authorization: "Bearer old-token" },
    });

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.get("Authorization")).toBe("Bearer test-token");
  });

  it("propagates token acquisition errors", async () => {
    getAccessTokenSilently.mockRejectedValue(new Error("token error"));
    fetcher = createAuthenticatedFetcher(config, getAccessTokenSilently);

    await expect(fetcher("http://api.test/data")).rejects.toThrow(
      "token error",
    );
    expect(fetch).not.toHaveBeenCalled();
  });

  it("propagates fetch errors", async () => {
    fetch.mockRejectedValue(new Error("network error"));

    await expect(fetcher("http://api.test/data")).rejects.toThrow(
      "network error",
    );
  });
});
