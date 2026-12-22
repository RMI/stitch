/**
 * Remembers which view of the resources list's "Data source mix" column a user
 * chose. Local storage, so the choice carries over to new tabs and visits.
 *
 * Storage can be unavailable (some privacy modes throw on every access), so
 * both functions treat any storage error as "nothing remembered".
 */
export const SOURCE_VIEW_STORAGE_KEY = "stitch.resources.sourceView";

// "percent": the share of data fields each source supplies.
// "count": one box per attached source.
export const DEFAULT_SOURCE_VIEW = "percent";
const SOURCE_VIEWS = ["count", "percent"];

export function getRememberedSourceView() {
  try {
    const stored = window.localStorage.getItem(SOURCE_VIEW_STORAGE_KEY);
    return SOURCE_VIEWS.includes(stored) ? stored : DEFAULT_SOURCE_VIEW;
  } catch {
    return DEFAULT_SOURCE_VIEW;
  }
}

export function rememberSourceView(view) {
  try {
    window.localStorage.setItem(SOURCE_VIEW_STORAGE_KEY, view);
  } catch {
    // Unavailable storage just means the choice is not remembered.
  }
}
