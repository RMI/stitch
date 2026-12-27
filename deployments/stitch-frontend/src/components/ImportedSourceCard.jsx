import {
  DEFAULT_FIELD_COLOR,
  SOURCE_COLORS,
  SOURCE_LABELS,
  UNKNOWN_SOURCE_LABEL,
} from "../constants/sourceMeta";
import SourceDetails from "./SourceDetails";
import { SourceNameWithCount } from "./SourceRecordsLink";

// Information-only card for a source that is imported through the Stitch API.
// There is no pipeline to run for these, so the card has no controls.
export default function ImportedSourceCard({
  source,
  publisher,
  recordDescription,
  dataUrl,
  metrics,
}) {
  const label = SOURCE_LABELS[source] ?? UNKNOWN_SOURCE_LABEL;

  return (
    <section
      id={source}
      className="scroll-mt-20 rounded-md border border-line border-l-4 bg-panel p-4 focus:outline-none focus:ring-2 focus:ring-energy"
      style={{ borderLeftColor: SOURCE_COLORS[source] ?? DEFAULT_FIELD_COLOR }}
    >
      <h3 className="text-lg font-semibold text-ink">
        <SourceNameWithCount
          source={source}
          name={label}
          recordCount={metrics?.record_count}
        />
      </h3>
      <dl className="mt-3 space-y-3 text-sm">
        <div>
          <dt className="font-medium text-ink-muted">Published by</dt>
          <dd className="text-ink">{publisher}</dd>
        </div>
        <div>
          <dt className="font-medium text-ink-muted">Each record is</dt>
          <dd className="text-ink">{recordDescription}</dd>
        </div>
      </dl>
      <SourceDetails metrics={metrics} />
      <a
        href={dataUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="mt-4 inline-block text-sm font-medium text-primary underline"
      >
        View original data
        <span className="sr-only"> for {label} (opens in a new tab)</span>
      </a>
    </section>
  );
}
