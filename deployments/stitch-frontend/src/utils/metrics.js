/** "GEM" -> "GEM (2,480)". Just the name while the count is unknown. */
export function formatNameWithCount(name, count) {
  return count == null ? name : `${name} (${count.toLocaleString()})`;
}

/** `part` as a percentage of `total`, to one decimal place. */
export function formatShare(part, total) {
  if (!total) return "–";
  const percent = (part / total) * 100;
  if (percent > 0 && percent < 0.1) return "<0.1%";
  return `${percent.toLocaleString(undefined, { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
}
