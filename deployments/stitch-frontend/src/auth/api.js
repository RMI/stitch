import {
  DEMO_HIDE_SOURCES_HEADER,
  demoHideSourcesHeaderValue,
} from "./demoAccess";

/**
 * Returns a `fetch`-compatible function that automatically attaches a Bearer
 * token to every request. The token is acquired on each call via Auth0's
 * `getAccessTokenSilently`, so callers never handle tokens directly.
 *
 * @param {object} config - Runtime frontend config object.
 * @param {Function} getAccessTokenSilently - Auth0 SDK method for obtaining
 *   an access token without user interaction.
 * @returns {Function} An async `(url, options?) => Response` fetcher.
 */
export function createAuthenticatedFetcher(config, getAccessTokenSilently) {
  return async (url, options = {}) => {
    const token = await getAccessTokenSilently({
      authorizationParams: { audience: config.auth0.audience },
    });
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${token}`);
    // SFW spike demo switch; the API ignores it unless auth is disabled.
    const hiddenSources = demoHideSourcesHeaderValue();
    if (hiddenSources) {
      headers.set(DEMO_HIDE_SOURCES_HEADER, hiddenSources);
    }
    return fetch(url, { ...options, headers });
  };
}
