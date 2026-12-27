const DATE_FORMAT = { year: "numeric", month: "long", day: "numeric" };

// How recent a source's data is, and whether we have production figures for it.
// `metrics` is the source's entry from the metrics endpoint. `production` is how
// often the figures are reported, for a source whose importer doesn't say.
// Lines we have nothing to say for are left out.
export default function SourceDetails({ metrics, production }) {
  const lastUpdated = metrics?.source_updated_on;
  const lastImportedAt = metrics?.last_imported_at;
  const productionReported = metrics?.production_reported ?? production;
  if (!lastUpdated && !lastImportedAt && !productionReported) return null;

  return (
    <div className="mt-3 space-y-1 text-sm text-ink">
      {lastUpdated ? (
        <p>
          Last updated:{" "}
          {/* A plain date is read as UTC, so show it in UTC to keep the day. */}
          {new Date(lastUpdated).toLocaleDateString(undefined, {
            ...DATE_FORMAT,
            timeZone: "UTC",
          })}
        </p>
      ) : null}
      {lastImportedAt ? (
        <p>
          Imported:{" "}
          {new Date(lastImportedAt).toLocaleDateString(undefined, DATE_FORMAT)}
        </p>
      ) : null}
      {productionReported ? (
        <p>Production data available ({productionReported})</p>
      ) : null}
    </div>
  );
}
