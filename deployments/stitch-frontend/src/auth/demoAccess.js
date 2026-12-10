// SFW spike: switch which licensed sources the local dev user can see, so a
// demo can show sources being hidden without Auth0. The API reads the header
// only when auth is disabled; with auth on, it has no effect.

export const DEMO_HIDE_SOURCES_HEADER = "X-Stitch-Demo-Hide-Sources";

const STORAGE_KEY = "stitch.demoAccess";

// One option per access profile the API precomputes (see
// deployments/api/src/stitch/api/db/read_model/permissions.py).
export const DEMO_ACCESS_OPTIONS = [
  { key: "all", label: "All sources", hiddenSources: [] },
  { key: "no-lmop", label: "Without EPA LMOP", hiddenSources: ["lmop"] },
  {
    key: "no-waste-atlas",
    label: "Without Waste Atlas",
    hiddenSources: ["waste_atlas"],
  },
  {
    key: "public",
    label: "Public sources only",
    hiddenSources: ["lmop", "waste_atlas"],
  },
];

const DEFAULT_OPTION = DEMO_ACCESS_OPTIONS[0];

export function getDemoAccess() {
  let stored = null;
  try {
    stored = window.localStorage.getItem(STORAGE_KEY);
  } catch {
    // Storage can be unavailable (private mode, blocked cookies): show everything.
  }
  return (
    DEMO_ACCESS_OPTIONS.find((option) => option.key === stored) ??
    DEFAULT_OPTION
  );
}

export function setDemoAccess(key) {
  try {
    window.localStorage.setItem(STORAGE_KEY, key);
  } catch {
    // Without storage the choice can't stick; the default (all sources) applies.
  }
}

// Header value for the current choice, or null when nothing is hidden.
export function demoHideSourcesHeaderValue() {
  const { hiddenSources } = getDemoAccess();
  return hiddenSources.length ? hiddenSources.join(",") : null;
}
