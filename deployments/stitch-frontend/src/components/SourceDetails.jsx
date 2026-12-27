import { SOURCE_DETAILS } from "../constants/sourceDetails";

const DATE_FORMAT = { year: "numeric", month: "long", day: "numeric" };

// How recent a source's data is, and whether we have production figures for it.
// Lines we have nothing to say for are left out.
export default function SourceDetails({ source, lastImportedAt }) {
  const { lastUpdated, production } = SOURCE_DETAILS[source] ?? {};
  if (!lastUpdated && !lastImportedAt && !production) return null;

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
      {production ? <p>Production data available ({production})</p> : null}
    </div>
  );
}
