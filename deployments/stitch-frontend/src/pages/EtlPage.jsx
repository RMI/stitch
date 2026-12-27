import { useEffect, useState } from "react";
import { useLocation } from "react-router";
import { useAuth0 } from "@auth0/auth0-react";
import { useConfig } from "../config/useConfig";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import StructuredDataView from "../components/StructuredDataView";
import Button from "../components/Button";
import Input from "../components/Input";
import StateBadge from "../components/StateBadge";
import ImportedSourceCard from "../components/ImportedSourceCard";
import SourceDetails from "../components/SourceDetails";
import { SourceNameWithCount } from "../components/SourceRecordsLink";
import { IMPORTED_SOURCES } from "../constants/importedSources";
import { useMetrics } from "../hooks/useResources";
import { formatNameWithCount } from "../utils/metrics";

// Per-ETL run parameters. Empty number/text fields are omitted from the
// request body so the service falls back to its env-derived defaults.
const GEM_FIELDS = [
  {
    key: "payload_limit",
    label: "Payload limit",
    type: "number",
    help: "Optional cap on payloads posted this run. Leave blank to post all.",
  },
  {
    key: "gem_xlsx_sheet",
    label: "GEM xlsx sheet",
    type: "text",
    placeholder: "Main data",
    help: "Excel sheet name to load. Leave blank to use the configured default.",
  },
];

const CCR_FIELDS = [
  {
    key: "payload_limit",
    label: "Payload limit",
    type: "number",
    help: "Optional cap on payloads posted this run. Leave blank to post all.",
  },
  {
    key: "xlsx_sheet",
    label: "CCR xlsx sheet",
    type: "text",
    placeholder: "Reservoirs",
    help: "Excel sheet name to load. Leave blank to use the configured default.",
  },
];

// Mirrors stitch-etl-ogsi's BcStartRequest (payload_limit + use_cached); the BC
// ETL fetches live from the BCER API + reserves CSV, so there is no sheet input.
const BC_FIELDS = [
  {
    key: "payload_limit",
    label: "Payload limit",
    type: "number",
    help: "Optional cap on payloads posted this run. Leave blank to post all.",
  },
  {
    key: "use_cached",
    label: "Reuse cached BCER data (if within TTL)",
    type: "checkbox",
  },
];

// No run parameters needed as of 2026-09-23 for ALB or NOR.
const ALB_FIELDS = [];
const NOR_FIELDS = [];

const WOODMAC_FIELDS = [
  {
    key: "payload_limit",
    label: "Payload limit",
    type: "number",
    help: "Optional cap on payloads posted this run. Leave blank to post all.",
  },
  {
    key: "query_limit",
    label: "Query limit",
    type: "number",
    help: "Optional cap on rows requested from the WoodMac query.",
  },
  {
    key: "use_cached",
    label: "Reuse cached WoodMac result (if within TTL)",
    type: "checkbox",
  },
];

async function parseJsonResponse(response) {
  const text = await response.text();

  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return { raw: text };
  }
}

function EtlPanel({
  source,
  title,
  metrics,
  production,
  description,
  baseUrl,
  fields,
  getToken,
  onStatusRefreshed,
}) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(
      fields.map((field) => [
        field.key,
        field.type === "checkbox" ? false : "",
      ]),
    ),
  );
  const [starting, setStarting] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [record, setRecord] = useState(null);
  const [error, setError] = useState(null);

  function setField(key, value) {
    setValues((prev) => ({ ...prev, [key]: value }));
  }

  function buildRequestBody() {
    const body = {};

    for (const field of fields) {
      const value = values[field.key];

      if (field.type === "checkbox") {
        body[field.key] = Boolean(value);
      } else if (value !== "" && value != null) {
        body[field.key] = field.type === "number" ? Number(value) : value;
      }
    }

    return body;
  }

  async function handleStart() {
    setStarting(true);
    setError(null);

    try {
      const token = await getToken();

      const response = await fetch(`${baseUrl}/start`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(buildRequestBody()),
      });

      const parsed = await parseJsonResponse(response);

      if (response.status === 409) {
        setError({
          status: 409,
          message: "A run is already in progress — refresh status to check.",
          body: parsed,
        });
        return;
      }

      if (!response.ok) {
        setError({ status: response.status, body: parsed });
        return;
      }

      setRecord(parsed);
    } catch (err) {
      setError({
        status: null,
        body: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setStarting(false);
    }
  }

  async function handleRefresh() {
    setRefreshing(true);
    setError(null);

    try {
      // GET /status is unauthenticated per the ETL OpenAPI spec.
      const response = await fetch(`${baseUrl}/status`);
      const parsed = await parseJsonResponse(response);

      if (!response.ok) {
        setError({ status: response.status, body: parsed });
        return;
      }

      setRecord(parsed);
      // The run may have added records since the counts were loaded.
      onStatusRefreshed();
    } catch (err) {
      setError({
        status: null,
        body: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setRefreshing(false);
    }
  }

  const isRunning = record?.state === "running";

  return (
    <section
      id={source}
      className="scroll-mt-20 rounded-md border border-line bg-panel p-4 focus:outline-none focus:ring-2 focus:ring-energy"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold text-ink">
          <SourceNameWithCount
            source={source}
            name={title}
            recordCount={metrics?.record_count}
          />
        </h2>
        <StateBadge state={record?.state} />
      </div>
      <p className="mt-1 text-sm text-ink-muted">{description}</p>
      <SourceDetails metrics={metrics} production={production} />

      <div className="mt-4 space-y-4">
        {fields.map((field) =>
          field.type === "checkbox" ? (
            <div key={field.key}>
              <label className="flex items-center gap-3 text-sm font-medium text-ink">
                <input
                  type="checkbox"
                  checked={values[field.key]}
                  onChange={(e) => setField(field.key, e.target.checked)}
                  className="accent-primary"
                />
                <span>{field.label}</span>
              </label>
            </div>
          ) : (
            <div key={field.key}>
              <label className="block text-sm font-medium text-ink">
                <span className="mb-1 block">{field.label}</span>
                <Input
                  type={field.type}
                  value={values[field.key]}
                  onChange={(e) => setField(field.key, e.target.value)}
                  placeholder={field.placeholder}
                  min={field.type === "number" ? 1 : undefined}
                  className="w-full"
                />
              </label>
              {field.help ? (
                <p className="mt-1 text-xs text-ink-muted">{field.help}</p>
              ) : null}
            </div>
          ),
        )}
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <Button
          onClick={handleStart}
          disabled={starting || isRunning}
          variant="primary"
        >
          {starting ? "Starting…" : "Start run"}
        </Button>
        <Button
          onClick={handleRefresh}
          disabled={refreshing}
          variant="secondary"
        >
          {refreshing ? "Refreshing…" : "Refresh status"}
        </Button>
      </div>

      {error ? (
        <div className="mt-4 rounded-md border border-danger/25 bg-danger-soft p-3 text-sm text-danger">
          {error.message ? (
            <p className="mb-2 font-medium">{error.message}</p>
          ) : null}
          <StructuredDataView
            data={{ status: error.status, response: error.body }}
            label={`${title} error`}
          />
        </div>
      ) : null}

      <div className="mt-4 border-t border-line pt-4">
        <h3 className="mb-2 text-sm font-semibold text-ink">Run status</h3>
        {record ? (
          <StructuredDataView data={record} label={`${title} run status`} />
        ) : (
          <p className="text-sm text-ink-muted">
            No run started yet. Start a run or refresh to fetch the latest
            status.
          </p>
        )}
      </div>
    </section>
  );
}

export default function EtlPage() {
  useDocumentTitle("Data sources");
  const config = useConfig();
  const { getAccessTokenSilently } = useAuth0();
  const {
    data: metrics,
    isLoading,
    isError,
    refetch: refetchMetrics,
  } = useMetrics();
  const { hash } = useLocation();
  const sources = metrics?.all_sources.sources;
  const sourceMetrics = Object.fromEntries(
    (sources ?? []).map((item) => [item.source, item]),
  );

  // A link such as /sources#gem goes to that source's card, and the focus outlines
  // it. The cards grow when the metrics arrive, so wait for them.
  useEffect(() => {
    if (isLoading) return;
    const card = document.getElementById(hash.slice(1));
    if (!card) return;
    card.tabIndex = -1;
    card.focus({ preventScroll: true });
    card.scrollIntoView({ block: "start" });
  }, [hash, isLoading]);

  const getToken = () =>
    getAccessTokenSilently({
      authorizationParams: { audience: config.auth0.audience },
    });

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">
          {formatNameWithCount("Data sources", sources?.length)}
        </h1>
        <p className="mt-2 text-sm text-ink-muted">
          Where the oil and gas data in Stitch comes from, and how it gets here.
          The number after each name is how many of its records are in Stitch.
          Select it to list the resources that use them.
        </p>
        <p className="mt-2 text-sm text-ink-muted">
          Where a source has production data available, we have collected its
          figures, but they aren't in Stitch yet.
        </p>
        {isError ? (
          <p role="alert" className="mt-2 text-sm text-danger">
            The record counts couldn't be loaded. Reload the page to try again.
          </p>
        ) : null}
      </div>

      <div className="mb-4">
        <h2 className="text-xl font-semibold text-ink">Pipeline runs</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Stitch loads these sources itself. Start a run to load the data, then
          refresh to check its status. Only one run per pipeline may be active
          at a time.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <EtlPanel
          source="gem"
          title="GEM"
          metrics={sourceMetrics.gem}
          description="Load GEM oil & gas data from the configured spreadsheet and post it to Stitch."
          baseUrl={`${config.etlBaseUrl}/gem`}
          fields={GEM_FIELDS}
          getToken={getToken}
          onStatusRefreshed={refetchMetrics}
        />
        <EtlPanel
          source="wm"
          title="WoodMac"
          metrics={sourceMetrics.wm}
          description="Fetch WoodMac query results and post them to Stitch."
          baseUrl={`${config.etlBaseUrl}/wm`}
          fields={WOODMAC_FIELDS}
          getToken={getToken}
          onStatusRefreshed={refetchMetrics}
        />
        <EtlPanel
          source="ccr"
          title="CCR"
          metrics={sourceMetrics.ccr}
          description="Load C&C Reservoirs field data from the configured spreadsheet and post it to Stitch."
          baseUrl={`${config.etlBaseUrl}/ccr`}
          fields={CCR_FIELDS}
          getToken={getToken}
          onStatusRefreshed={refetchMetrics}
        />
        <EtlPanel
          source="bc"
          title="BC"
          metrics={sourceMetrics.bc}
          description="Fetch BC Energy Regulator (BCER) field data and post it to Stitch."
          baseUrl={`${config.etlBaseUrl}/bc`}
          fields={BC_FIELDS}
          getToken={getToken}
          onStatusRefreshed={refetchMetrics}
        />
        <EtlPanel
          source="alb"
          title="Alberta"
          metrics={sourceMetrics.alb}
          description="Load Alberta Energy Regulator field data from the configured spreadsheet and post it to Stitch."
          baseUrl={`${config.etlBaseUrl}/alb`}
          fields={ALB_FIELDS}
          getToken={getToken}
          onStatusRefreshed={refetchMetrics}
        />
        <EtlPanel
          source="nor"
          title="Norway"
          metrics={sourceMetrics.nor}
          // stitch-og-utils has Norway's production, but this pipeline sends its
          // fields, so the records can't say so.
          production="monthly"
          description="Fetch Norwegian Offshore Directorate (Sodir) field data and post it to Stitch."
          baseUrl={`${config.etlBaseUrl}/nor`}
          fields={NOR_FIELDS}
          getToken={getToken}
          onStatusRefreshed={refetchMetrics}
        />
      </div>

      <div className="mb-4 mt-10">
        <h2 className="text-xl font-semibold text-ink">
          Imported through the API
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          These public datasets are prepared outside Stitch and then imported,
          so there is nothing to run here. Their field outlines come from the
          publisher or are built from well locations, and each dataset can be
          matched against GEM after import.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {IMPORTED_SOURCES.map((importedSource) => (
          <ImportedSourceCard
            key={importedSource.source}
            {...importedSource}
            metrics={sourceMetrics[importedSource.source]}
          />
        ))}
      </div>
    </div>
  );
}
