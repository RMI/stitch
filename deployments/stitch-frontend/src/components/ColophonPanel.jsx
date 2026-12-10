import { useEffect, useMemo, useRef, useState } from "react";
import { useAuth0 } from "@auth0/auth0-react";
import { useQueryClient } from "@tanstack/react-query";
import { createAuthenticatedFetcher } from "../auth/api";
import useBackendDiagnostics from "../hooks/useBackendDiagnostics";
import { useConfig } from "../config/useConfig";

function getConnectionInfo() {
  const nav = navigator;

  if (!("connection" in nav)) {
    return "Not available";
  }

  const connection = nav.connection;
  const effectiveType = connection?.effectiveType ?? "unknown";
  const downlink = connection?.downlink;

  if (typeof downlink === "number") {
    return `${effectiveType} (${downlink} Mbps)`;
  }

  return effectiveType;
}

function useSystemInfo() {
  return useMemo(
    () => ({
      userAgent: navigator.userAgent,
      screenResolution: `${window.innerWidth}x${window.innerHeight}`,
      connectionType: getConnectionInfo(),
      language: navigator.language || "N/A",
      devicePixelRatio: `${window.devicePixelRatio}x`,
    }),
    [],
  );
}

function formatBackendSection(config, state) {
  if (state.loading) {
    return {
      Status: "Loading...",
    };
  }

  if (state.error) {
    return {
      Status: "Unavailable",
      Error: state.error,
      Endpoint: `${config.apiV2BaseUrl}/health/details`,
    };
  }

  if (!state.data || typeof state.data !== "object") {
    return {
      Status: "Unavailable",
      Endpoint: `${config.apiV2BaseUrl}/health/details`,
    };
  }

  const health = state.data.health ?? {};
  const authMe = state.data.authMe ?? {};
  const runtime = health.runtime ?? {};
  const auth = health.auth ?? {};
  const frontend = health.frontend ?? {};
  const database = health.database ?? {};
  const build = health.build ?? {};
  const claims = authMe.claims ?? {};
  const authUser = authMe.user ?? {};
  const permissions = Array.isArray(claims.permissions)
    ? claims.permissions
    : [];

  const section = {
    Status: health.status ?? "unknown",
    Service: health.service ?? "unknown",
    Environment: runtime.environment ?? "unknown",
    "Started At": runtime.started_at ?? "unknown",
    "Uptime (s)": String(runtime.uptime_seconds ?? "unknown"),
    "Auth Disabled": String(auth.disabled ?? "unknown"),
    "Auth Validated": String(auth.startup_validated ?? "unknown"),
    "Frontend Origin": frontend.origin ?? "unknown",
    "DB Dialect": database.dialect ?? "unknown",
    "DB Host": database.host ?? "n/a",
    "DB Port": String(database.port ?? "n/a"),
    "DB Name": database.database ?? "unknown",
    "DB Reachable": String(database.reachable ?? "unknown"),
    "Build Version": build.app_version ?? "unknown",
    "Build ID": build.build_id ?? "unknown",
    "Build Git SHA": build.git_sha
      ? String(build.git_sha).slice(0, 7)
      : "unknown",
    "Build Time": build.build_time ?? "unknown",
  };

  if (state.data.authMeError) {
    return {
      ...section,
      "Auth Claims Status": "Unavailable",
      "Auth Claims Error": state.data.authMeError,
    };
  }

  if (!state.authClaimsRequested) {
    return {
      ...section,
      "Auth Claims Status": "Not requested",
    };
  }

  return {
    ...section,
    "Auth Claims Status": "Available",
    "Auth Subject": claims.sub ?? "unknown",
    "Auth User ID": authUser.id != null ? String(authUser.id) : "unknown",
    "Auth Email": claims.email ?? authUser.email ?? "unknown",
    "Auth Name": claims.name ?? authUser.name ?? "unknown",
    "Auth Permissions":
      permissions.length > 0 ? permissions.join(", ") : "none",
  };
}

function redactToken(token) {
  if (!token) {
    return "Unavailable";
  }

  if (token.length <= 24) {
    return token;
  }

  return `${token.slice(0, 12)}...${token.slice(-8)}`;
}

function getApiDocsUrl(apiBaseUrl) {
  if (!apiBaseUrl) {
    return null;
  }

  const match = apiBaseUrl.match(/^(.*)\/api\/v1\/?$/);
  if (!match) {
    return null;
  }

  return `${match[1]}/docs`;
}

export default function ColophonPanel({ diagnosticsOpen = false }) {
  const config = useConfig();
  const queryClient = useQueryClient();
  const systemInfo = useSystemInfo();
  const { getAccessTokenSilently, isAuthenticated, isLoading } = useAuth0();
  const authenticatedFetcher = useMemo(() => {
    if (!isAuthenticated) {
      return null;
    }
    return createAuthenticatedFetcher(config, getAccessTokenSilently);
  }, [config, getAccessTokenSilently, isAuthenticated]);
  const backendDiagnostics = useBackendDiagnostics(
    config.apiV2BaseUrl,
    diagnosticsOpen,
    authenticatedFetcher,
  );
  const backendDiagnosticsWithAuth = useMemo(
    () => ({
      ...backendDiagnostics,
      authClaimsRequested: isAuthenticated,
    }),
    [backendDiagnostics, isAuthenticated],
  );

  const [accessToken, setAccessToken] = useState("");
  const [tokenStatus, setTokenStatus] = useState("Loading...");
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const [tokenCopied, setTokenCopied] = useState(false);
  const [tokenCopyError, setTokenCopyError] = useState(false);
  const [tokenRefreshStatus, setTokenRefreshStatus] = useState("idle");
  const [tokenMenuOpen, setTokenMenuOpen] = useState(false);
  const tokenMenuRef = useRef(null);
  const tokenMenuButtonRef = useRef(null);
  const tokenRefreshResetTimer = useRef(null);

  useEffect(() => {
    return () => window.clearTimeout(tokenRefreshResetTimer.current);
  }, []);

  useEffect(() => {
    function handleClickOutside(event) {
      if (
        tokenMenuRef.current &&
        !tokenMenuRef.current.contains(event.target)
      ) {
        setTokenMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const apiDocsUrl = getApiDocsUrl(config.apiBaseUrl);

  useEffect(() => {
    let cancelled = false;

    async function loadToken() {
      if (isLoading) {
        return;
      }

      if (!isAuthenticated) {
        setTokenStatus("Not authenticated");
        setAccessToken("");
        return;
      }

      try {
        const token = await getAccessTokenSilently({
          authorizationParams: { audience: config.auth0.audience },
        });

        if (!cancelled) {
          setAccessToken(token);
          setTokenStatus("Available");
        }
      } catch (error) {
        console.error("Failed to load access token:", error);

        if (!cancelled) {
          setAccessToken("");
          setTokenStatus("Unavailable");
        }
      }
    }

    void loadToken();

    return () => {
      cancelled = true;
    };
  }, [
    config.auth0.audience,
    getAccessTokenSilently,
    isAuthenticated,
    isLoading,
  ]);

  const sections = {
    "Frontend Build Info": {
      Environment: config.appEnv,
      "API Base URL": config.apiBaseUrl,
      "API v2 Base URL": config.apiV2BaseUrl,
      "App Version": config.build.appVersion,
      "Build ID": config.build.buildId,
      "Git SHA": config.build.gitSha.slice(0, 7),
      "Node Version": config.build.nodeVersion,
      "Vite Version": config.build.viteVersion,
      "Build Time": config.build.buildTime,
      "Bearer Token": accessToken ? redactToken(accessToken) : tokenStatus,
    },
    "Backend Diagnostics": formatBackendSection(
      config,
      backendDiagnosticsWithAuth,
    ),
    "Runtime Info": {
      "User Agent": systemInfo.userAgent,
      "Screen Resolution": systemInfo.screenResolution,
      "Device Pixel Ratio": systemInfo.devicePixelRatio,
      Language: systemInfo.language,
      Connection: systemInfo.connectionType,
    },
  };

  async function handleCopy() {
    const safeSections = {
      ...sections,
      "Frontend Build Info": {
        ...sections["Frontend Build Info"],
        "Bearer Token": accessToken
          ? "[redacted - use Copy token]"
          : tokenStatus,
      },
    };

    const text = Object.entries(safeSections)
      .map(([section, values]) => {
        const body = Object.entries(values)
          .map(([key, value]) => `${key}: ${value}`)
          .join("\n");

        return `### ${section} ###\n${body}`;
      })
      .join("\n\n");

    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setCopyError(false);
      window.setTimeout(() => setCopied(false), 2000);
    } catch (error) {
      console.error("Failed to copy diagnostics:", error);
      setCopyError(true);
      setCopied(false);
      window.setTimeout(() => setCopyError(false), 2000);
    }
  }

  async function handleCopyToken() {
    if (!accessToken) {
      return;
    }

    // A refresh result may still be showing on this button; clear it so the
    // copy feedback is what the user sees.
    setTokenRefreshStatus("idle");

    try {
      await navigator.clipboard.writeText(accessToken);
      setTokenCopied(true);
      setTokenCopyError(false);
      window.setTimeout(() => setTokenCopied(false), 2000);
    } catch (error) {
      console.error("Failed to copy token:", error);
      setTokenCopyError(true);
      setTokenCopied(false);
      window.setTimeout(() => setTokenCopyError(false), 2000);
    }
  }

  // Logging out now ends the Auth0 session (STIT-721), so a quick log out and
  // back in no longer picks up permission changes. Skipping the token cache
  // makes Auth0 issue a new token that carries the user's current permissions;
  // the diagnostics and any loaded app data are then refetched with it.
  async function handleRefreshToken() {
    if (tokenRefreshStatus === "refreshing") {
      return;
    }

    // The menu item is about to disappear; keep keyboard focus on the arrow.
    setTokenMenuOpen(false);
    tokenMenuButtonRef.current?.focus();
    // Cancel an earlier refresh's label reset so it can't end this one early.
    window.clearTimeout(tokenRefreshResetTimer.current);
    setTokenRefreshStatus("refreshing");

    try {
      const token = await getAccessTokenSilently({
        authorizationParams: { audience: config.auth0.audience },
        cacheMode: "off",
      });

      setAccessToken(token);
      setTokenStatus("Available");
      backendDiagnostics.reload();
      void queryClient.invalidateQueries();
      setTokenRefreshStatus("refreshed");
    } catch (error) {
      console.error("Failed to refresh access token:", error);
      setTokenRefreshStatus("failed");
    }

    tokenRefreshResetTimer.current = window.setTimeout(
      () => setTokenRefreshStatus("idle"),
      2000,
    );
  }

  return (
    <div className="border-b border-line bg-surface">
      <div className="mx-auto max-w-6xl px-4 py-4 sm:px-6 lg:px-8">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-ink">Diagnostics</h2>

          <div className="flex flex-wrap items-center justify-end gap-2">
            {/* Copy is the everyday action; refreshing is occasional, so it
                sits behind the arrow. The main button also shows the refresh
                result, since the menu has closed by then. */}
            <div
              ref={tokenMenuRef}
              className="relative inline-flex"
              onKeyDown={(event) => {
                if (event.key === "Escape" && tokenMenuOpen) {
                  setTokenMenuOpen(false);
                  tokenMenuButtonRef.current?.focus();
                }
              }}
            >
              <button
                type="button"
                onClick={() => void handleCopyToken()}
                // Copying mid-refresh would copy the token being replaced.
                disabled={!accessToken || tokenRefreshStatus === "refreshing"}
                className="rounded-l-md border border-line bg-panel px-3 py-1.5 text-sm font-medium text-ink transition-colors hover:border-line-strong hover:bg-surface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
                title="Copy raw access token for API tools"
              >
                {tokenRefreshStatus === "refreshing"
                  ? "Refreshing..."
                  : tokenRefreshStatus === "refreshed"
                    ? "Token refreshed!"
                    : tokenRefreshStatus === "failed"
                      ? "Refresh failed"
                      : tokenCopied
                        ? "Token copied!"
                        : tokenCopyError
                          ? "Token copy failed"
                          : "Copy token"}
              </button>
              <button
                ref={tokenMenuButtonRef}
                type="button"
                onClick={() => setTokenMenuOpen((open) => !open)}
                // Stays enabled during a refresh so it can keep keyboard focus;
                // the menu item is what blocks a second refresh.
                disabled={!isAuthenticated}
                aria-label="More token actions"
                aria-expanded={tokenMenuOpen}
                aria-controls="token-actions-menu"
                className="-ml-px rounded-r-md border border-line bg-panel px-2 py-1.5 text-xs text-ink transition-colors hover:border-line-strong hover:bg-surface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span aria-hidden="true">▼</span>
              </button>

              {tokenMenuOpen && (
                <div
                  id="token-actions-menu"
                  className="absolute right-0 top-full z-10 mt-1 min-w-max rounded-md border border-line bg-panel py-1 shadow-sm"
                >
                  <button
                    type="button"
                    onClick={() => void handleRefreshToken()}
                    disabled={tokenRefreshStatus === "refreshing"}
                    className="block w-full px-3 py-1.5 text-left text-sm text-ink hover:bg-surface focus:outline-none focus-visible:bg-surface disabled:cursor-not-allowed disabled:opacity-50"
                    title="Get a new access token with your latest permissions"
                  >
                    Refresh token
                  </button>
                </div>
              )}
            </div>

            {apiDocsUrl ? (
              <>
                <a
                  href={apiDocsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-md border border-line bg-panel px-3 py-1.5 text-sm font-medium text-ink transition-colors hover:border-line-strong hover:bg-surface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 focus-visible:ring-offset-2"
                  title="Open FastAPI docs"
                >
                  API docs
                </a>
                <a
                  href={`${config.apiV2BaseUrl}/docs`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-md border border-line bg-panel px-3 py-1.5 text-sm font-medium text-ink transition-colors hover:border-line-strong hover:bg-surface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 focus-visible:ring-offset-2"
                  title="Open FastAPI docs for API v2"
                >
                  API v2 docs
                </a>
              </>
            ) : (
              <span
                className="rounded-md border border-danger/25 bg-danger-soft px-3 py-1.5 text-sm font-medium text-danger"
                title="API docs URL unavailable for current API base URL"
              >
                API docs unavailable
              </span>
            )}

            <button
              type="button"
              onClick={() => void handleCopy()}
              className="rounded-md border border-line bg-panel px-3 py-1.5 text-sm font-medium text-ink transition-colors hover:border-line-strong hover:bg-surface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 focus-visible:ring-offset-2"
              title="Copy diagnostic information"
            >
              {copied ? "Copied!" : copyError ? "Copy failed" : "Copy"}
            </button>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {Object.entries(sections).map(([section, values]) => (
            <div
              key={section}
              className="rounded-md border border-line bg-panel p-4"
            >
              <h3 className="mb-2 text-sm font-semibold text-ink">{section}</h3>

              <dl className="space-y-2 text-sm">
                {Object.entries(values).map(([key, value]) => (
                  <div
                    key={key}
                    className="grid gap-1 sm:grid-cols-[140px_1fr] sm:gap-3"
                  >
                    <dt className="font-medium text-ink-muted">{key}</dt>
                    <dd className="break-all text-ink">{value}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
