import { useState } from "react";
import { Link } from "react-router";
import Card from "../components/Card";
import SourceRecordsLink from "../components/SourceRecordsLink";
import { getCountryName } from "../constants/countries";
import {
  DEFAULT_FIELD_COLOR,
  INTERNAL_SOURCES,
  SOURCE_COLORS,
  SOURCE_LABELS,
} from "../constants/sourceMeta";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useHasPermission } from "../hooks/usePermissions";
import { useMergeCandidates, useMetrics } from "../hooks/useResources";
import { formatShare } from "../utils/metrics";

const SOURCE_SETS = [
  { key: "all_sources", label: "All sources" },
  { key: "public_sources", label: "Only public sources" },
];

const LINK_CLASS = "font-medium text-primary underline";

function getSourceLabel(source) {
  return SOURCE_LABELS[source] ?? source;
}

function SourceSetToggle({ selected, onChange }) {
  return (
    <div
      role="group"
      aria-label="Sources to count"
      className="inline-flex overflow-hidden rounded-md border border-line-strong"
    >
      {SOURCE_SETS.map(({ key, label }) => (
        <button
          key={key}
          type="button"
          aria-pressed={selected === key}
          onClick={() => onChange(key)}
          className={`min-h-9 cursor-pointer px-3 text-sm font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-energy ${selected === key ? "bg-primary text-white" : "bg-panel text-ink hover:bg-primary-soft"}`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

function Stat({ title, value, children }) {
  return (
    <Card title={title}>
      <p className="text-3xl font-semibold">{value}</p>
      {children ? <p className="mt-1 text-ink-muted">{children}</p> : null}
    </Card>
  );
}

function SourcesCard({ sources }) {
  return (
    <Card title="Data sources">
      <p className="mb-3 text-ink-muted">
        “Matched” is the share of a source's resources that also have another
        source attached. Select a source to read about it, or its number of
        records to list the resources that use them.
      </p>
      <table className="w-full tabular-nums">
        <thead>
          <tr className="border-b border-line text-ink-muted">
            <th className="py-2 text-left font-medium">Source</th>
            <th className="py-2 text-right font-medium">Records</th>
            <th className="py-2 pl-4 text-right font-medium">Matched</th>
          </tr>
        </thead>
        <tbody>
          {sources.map((item) => (
            <tr key={item.source} className="border-b border-line">
              <th scope="row" className="py-2 text-left font-normal">
                <span
                  aria-hidden="true"
                  className="mr-2 inline-block h-2.5 w-2.5 rounded-sm ring-1 ring-ink/10"
                  style={{
                    backgroundColor:
                      SOURCE_COLORS[item.source] ?? DEFAULT_FIELD_COLOR,
                  }}
                />
                {INTERNAL_SOURCES.includes(item.source) ? (
                  getSourceLabel(item.source)
                ) : (
                  <Link to={`/sources#${item.source}`} className={LINK_CLASS}>
                    {getSourceLabel(item.source)}
                  </Link>
                )}
              </th>
              <td className="py-2 text-right">
                <SourceRecordsLink
                  source={item.source}
                  recordCount={item.record_count}
                >
                  {item.record_count.toLocaleString()}
                </SourceRecordsLink>
              </td>
              <td className="py-2 text-right">
                {formatShare(
                  item.multi_source_resource_count,
                  item.resource_count,
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function CountriesCard({ countries }) {
  return (
    <Card title="Top 25 countries">
      <p className="mb-3 text-ink-muted">
        Select a country to list its resources. The list only uses sources you
        can read, so its total may differ.
      </p>
      <table className="w-full tabular-nums">
        <thead>
          <tr className="border-b border-line text-ink-muted">
            <th className="w-8 py-2 text-left font-medium">
              <span className="sr-only">Rank</span>
            </th>
            <th className="py-2 text-left font-medium">Country</th>
            <th className="py-2 text-right font-medium">Resources</th>
          </tr>
        </thead>
        <tbody>
          {countries.map(({ country, resource_count }, index) => (
            <tr key={country} className="border-b border-line">
              <td className="py-2 text-ink-muted">{index + 1}</td>
              <th scope="row" className="py-2 text-left font-normal">
                <Link
                  to={`/?${new URLSearchParams({ country })}`}
                  className={LINK_CLASS}
                >
                  {getCountryName(country)}
                </Link>
              </th>
              <td className="py-2 text-right">
                {resource_count.toLocaleString()}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

// Only rendered for people who can open the Merge review page.
function MergeReviewSection() {
  // The counts cover the whole queue, so one candidate is enough to get them.
  const { data, isError } = useMergeCandidates("oil-gas-fields", {
    page: 1,
    page_size: 1,
  });
  const counts = data?.status_counts;

  return (
    <section className="mt-8">
      <h2 className="text-xl font-semibold text-ink">Merge review progress</h2>
      <p className="mt-1 mb-4 text-sm text-ink-muted">
        Proposed merges of duplicate resources, whichever sources they use.{" "}
        <Link to="/merge-candidate-review" className={LINK_CLASS}>
          Open Merge review
        </Link>
      </p>
      {isError ? (
        <p role="alert" className="text-sm text-danger">
          The merge review counts couldn't be loaded. Reload the page to try
          again.
        </p>
      ) : null}
      {counts ? (
        <div className="grid gap-6 sm:grid-cols-3">
          <Stat
            title="Waiting for review"
            value={counts.PENDING.toLocaleString()}
          />
          <Stat title="Approved" value={counts.APPROVED.toLocaleString()} />
          <Stat title="Denied" value={counts.DENIED.toLocaleString()} />
        </div>
      ) : null}
    </section>
  );
}

export default function MetricsPage() {
  useDocumentTitle("Metrics");
  const [sourceSet, setSourceSet] = useState("all_sources");
  const { data, isLoading, isError } = useMetrics();
  const canReadMerges = useHasPermission("merge-candidate:read");

  const metrics = data?.[sourceSet];
  const publicSources = data?.public_sources.sources.map((s) => s.source) ?? [];
  const restrictedLabels = (data?.all_sources.sources ?? [])
    .filter(({ source }) => !publicSources.includes(source))
    .map(({ source }) => getSourceLabel(source));

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-ink">
        Metrics
      </h1>
      <p className="mt-2 text-sm text-ink-muted">
        How much oil and gas data is in Stitch, and how well it is matched
        across sources.
      </p>

      {isLoading ? (
        <p className="mt-6 text-sm text-ink-muted">Loading metrics…</p>
      ) : null}
      {isError ? (
        <p role="alert" className="mt-6 text-sm text-danger">
          The metrics couldn't be loaded. Reload the page to try again.
        </p>
      ) : null}

      {metrics ? (
        <>
          <div className="mt-6 mb-6 flex flex-wrap items-center gap-3">
            <SourceSetToggle selected={sourceSet} onChange={setSourceSet} />
            {restrictedLabels.length > 0 ? (
              <p className="text-sm text-ink-muted">
                “Only public sources” leaves out{" "}
                {restrictedLabels.join(" and ")}.
              </p>
            ) : null}
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <Stat
              title="Total resources"
              value={metrics.resource_count.toLocaleString()}
            >
              Oil and gas fields with at least one source attached.
            </Stat>
            <Stat
              title="Aggregation rate"
              value={formatShare(
                metrics.multi_source_resource_count,
                metrics.resource_count,
              )}
            >
              {metrics.multi_source_resource_count.toLocaleString()} of{" "}
              {metrics.resource_count.toLocaleString()} resources have more than
              one data source attached.
            </Stat>
          </div>

          <div className="mt-6 grid items-start gap-6 md:grid-cols-2">
            <SourcesCard sources={metrics.sources} />
            <CountriesCard countries={metrics.top_countries} />
          </div>
        </>
      ) : null}

      {canReadMerges ? <MergeReviewSection /> : null}
    </div>
  );
}
