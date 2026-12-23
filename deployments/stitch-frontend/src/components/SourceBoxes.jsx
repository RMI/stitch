import {
  SOURCES,
  SOURCE_ABBREVIATIONS,
  SOURCE_COLORS,
  SOURCE_LABELS,
  UNKNOWN_SOURCE_ABBREVIATION,
  UNKNOWN_SOURCE_LABEL,
  DEFAULT_FIELD_COLOR,
} from "../constants/sourceMeta";

function buildBoxes(sources) {
  const boxes = SOURCES.filter((source) => sources.includes(source)).map(
    (source) => ({
      source,
      abbreviation: SOURCE_ABBREVIATIONS[source],
      label: SOURCE_LABELS[source],
      color: SOURCE_COLORS[source],
    }),
  );
  if (sources.some((source) => !SOURCES.includes(source))) {
    boxes.push({
      source: "unknown",
      abbreviation: UNKNOWN_SOURCE_ABBREVIATION,
      label: UNKNOWN_SOURCE_LABEL,
      color: DEFAULT_FIELD_COLOR,
    });
  }
  return boxes;
}

// The brand colors range from yellow to navy, so no one text color is readable
// on all of them. This is WCAG relative luminance (with a simplified gamma);
// 0.21 is where dark and white text have equal contrast.
function getTextColorClass(hexColor) {
  const [red, green, blue] = [1, 3, 5].map(
    (start) => (parseInt(hexColor.slice(start, start + 2), 16) / 255) ** 2.2,
  );
  const luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue;
  return luminance > 0.21 ? "text-ink" : "text-white";
}

/** One box per source attached to a resource. Hover shows the full name. */
export default function SourceBoxes({ sources = [] }) {
  const boxes = buildBoxes(sources);

  if (boxes.length === 0) {
    return <p className="text-xs text-ink-muted">No source data</p>;
  }

  return (
    <div className="flex flex-wrap gap-1">
      {boxes.map(({ source, abbreviation, label, color }) => (
        <span
          key={source}
          role="img"
          aria-label={label}
          title={label}
          className={`relative flex h-5 w-7 items-center justify-center rounded-sm text-[10px] font-semibold ring-1 ring-ink/10 ${getTextColorClass(color)}`}
          style={{ backgroundColor: color }}
        >
          {abbreviation}
        </span>
      ))}
    </div>
  );
}
