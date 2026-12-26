/**
 * Remembers whether a reviewer left the merge comparison's "Other attributes"
 * section open, so it stays that way from one candidate to the next. Local
 * storage, so the choice carries over to new tabs and visits.
 *
 * Storage can be unavailable (some privacy modes throw on every access), so
 * both functions treat any storage error as "nothing remembered".
 */
export const OTHER_ATTRIBUTES_STORAGE_KEY =
  "stitch.mergeReview.otherAttributesOpen";

// Closed unless the reviewer opened it.
export function getRememberedOtherAttributesOpen() {
  try {
    return window.localStorage.getItem(OTHER_ATTRIBUTES_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export function rememberOtherAttributesOpen(isOpen) {
  try {
    window.localStorage.setItem(OTHER_ATTRIBUTES_STORAGE_KEY, String(isOpen));
  } catch {
    // Unavailable storage just means the choice is not remembered.
  }
}
