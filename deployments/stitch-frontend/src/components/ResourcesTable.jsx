import { useState } from "react";
import { Link } from "react-router";
import SourceBoxes from "./SourceBoxes";
import SourceMixBar from "./SourceMixBar";
import { getResourceField } from "../utils/resourceDisplay";
import { COLUMNS } from "../config/listColumns";
import {
  getRememberedSourceView,
  rememberSourceView,
} from "../config/sourceViewPreference";

const SOURCE_VIEW_OPTIONS = [
  { view: "count", symbol: "#", label: "Show attached sources" },
  { view: "percent", symbol: "%", label: "Show percent of data fields" },
];

function SourceViewToggle({ view, onChange }) {
  return (
    <div
      role="group"
      aria-label="Data source mix view"
      className="flex overflow-hidden rounded-sm border border-line-strong"
    >
      {SOURCE_VIEW_OPTIONS.map((option) => (
        <button
          key={option.view}
          type="button"
          aria-label={option.label}
          title={option.label}
          aria-pressed={view === option.view}
          onClick={() => onChange(option.view)}
          className={`h-6 w-7 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-energy ${view === option.view ? "bg-primary text-white" : "bg-panel hover:bg-primary-soft"}`}
        >
          {option.symbol}
        </button>
      ))}
    </div>
  );
}

function SortIndicator({ column, sortConfig }) {
  if (sortConfig.column !== column) {
    return (
      <span
        aria-hidden="true"
        className="ml-1 text-[0.65rem] text-line-strong/70"
      >
        ↕
      </span>
    );
  }
  return (
    <span aria-hidden="true" className="ml-1 text-[0.65rem] text-ink">
      {sortConfig.direction === "asc" ? "▲" : "▼"}
    </span>
  );
}

// Pointer-only extension of a row's name link, so clicking, middle-clicking or
// right-clicking anywhere in the row reaches the resource. Hidden from
// assistive tech and the tab order: the name cell holds the row's one real,
// named link.
function RowLinkOverlay({ href }) {
  return (
    <Link
      to={href}
      aria-hidden="true"
      tabIndex={-1}
      className="absolute inset-0"
    />
  );
}

export default function ResourcesTable({
  resources,
  sortConfig,
  onSort,
  isFetching,
  selectedIds,
  onToggleSelect,
  selectionAtLimit = false,
}) {
  const [sourceView, setSourceView] = useState(getRememberedSourceView);
  const selectable = Boolean(onToggleSelect);
  if (!resources?.length) return null;

  function handleSort(key) {
    onSort({
      column: key,
      direction:
        sortConfig.column === key && sortConfig.direction === "asc"
          ? "desc"
          : "asc",
    });
  }

  function handleSourceViewChange(view) {
    setSourceView(view);
    rememberSourceView(view);
  }

  const sorted = resources;

  return (
    // The spinner sits beside the horizontal scroll box, not inside it, so it
    // does not scroll away with the columns on narrow screens.
    <div className="relative rounded-md border border-line bg-panel">
      <div className="overflow-x-auto rounded-md">
        <table
          className={`w-full text-sm transition-opacity ${isFetching ? "pointer-events-none opacity-50" : ""}`}
          aria-busy={isFetching || undefined}
        >
          <thead className="bg-surface">
            <tr className="border-b border-line text-left text-xs font-semibold tracking-wide text-ink-muted">
              {selectable && (
                <th className="w-10 px-3 py-2">
                  <span className="sr-only">Select for merge</span>
                </th>
              )}
              {COLUMNS.map((col) =>
                col.sortable ? (
                  <th
                    key={col.key}
                    className="px-3 py-2"
                    aria-sort={
                      sortConfig.column !== col.key
                        ? "none"
                        : sortConfig.direction === "asc"
                          ? "ascending"
                          : "descending"
                    }
                  >
                    <button
                      onClick={() => handleSort(col.key)}
                      className="cursor-pointer select-none rounded-sm hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30"
                    >
                      {col.label}
                      <SortIndicator column={col.key} sortConfig={sortConfig} />
                    </button>
                  </th>
                ) : (
                  <th key={col.key} className="px-3 py-2">
                    {col.label}
                  </th>
                ),
              )}
              <th className="min-w-36 px-3 py-2">
                <div className="flex items-center gap-2">
                  <span>Data source mix</span>
                  <SourceViewToggle
                    view={sourceView}
                    onChange={handleSourceViewChange}
                  />
                </div>
              </th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((resource) => {
              const resourceHref = `/oil-gas-fields/${resource.id}`;

              const isSelected = selectable && selectedIds.has(resource.id);
              const isSelectionBlocked = selectionAtLimit && !isSelected;
              const resourceName =
                getResourceField(resource, "name") ?? `resource ${resource.id}`;

              return (
                // Each cell carries its own overlay so the whole row stays
                // clickable. The overlays are deliberately anchored to the <td>s
                // rather than the <tr>: CSS 2.1 leaves `position: relative`
                // undefined on table rows and WebKit ignores it, which made every
                // row's overlay resolve against the scroll container and cover the
                // entire table (STIT-737).
                <tr
                  key={resource.id}
                  className={`group border-b border-line/70 transition-colors ${isSelected ? "bg-primary-soft/40 hover:bg-primary-soft/60" : "hover:bg-surface"}`}
                >
                  {selectable && (
                    // The label fills the cell, so a click that just misses
                    // the box still toggles it rather than falling through to
                    // the row link and leaving the list.
                    <td className="w-10 p-0">
                      <label
                        className={`flex items-center justify-center px-3 py-2.5 ${isSelectionBlocked ? "cursor-not-allowed" : "cursor-pointer"}`}
                        title={
                          isSelectionBlocked
                            ? "A merge combines exactly two fields. Remove one to pick another."
                            : undefined
                        }
                      >
                        <input
                          type="checkbox"
                          aria-label={`Select ${resourceName} for merge`}
                          checked={isSelected}
                          disabled={isSelectionBlocked}
                          onChange={() => onToggleSelect(resource)}
                          className="h-4 w-4 cursor-[inherit] accent-bluespruce"
                        />
                      </label>
                    </td>
                  )}
                  {COLUMNS.map((col) => {
                    const rawValue = getResourceField(resource, col.key);
                    const value =
                      col.format && rawValue != null
                        ? col.format(rawValue)
                        : rawValue;

                    return (
                      <td
                        key={col.key}
                        className={`relative px-3 py-2.5 ${col.className}`}
                      >
                        {col.key === "name" ? (
                          <Link
                            to={resourceHref}
                            className="rounded-sm text-ink underline-offset-4 after:absolute after:inset-0 after:content-[''] focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 group-hover:underline"
                          >
                            {value ?? <span className="text-ink-muted">—</span>}
                          </Link>
                        ) : (
                          <>
                            {value ?? <span className="text-ink-muted">—</span>}
                            <RowLinkOverlay href={resourceHref} />
                          </>
                        )}
                      </td>
                    );
                  })}

                  <td className="relative px-3 py-2.5">
                    {/* The link wraps the content instead of covering it with
                        a RowLinkOverlay, which would block the hover text. Its
                        ::before fills the cell, but paints below the boxes and
                        bar segments because they are positioned and come later. */}
                    <Link
                      to={resourceHref}
                      tabIndex={-1}
                      className="block before:absolute before:inset-0"
                    >
                      {sourceView === "count" ? (
                        <SourceBoxes sources={resource.sources} />
                      ) : (
                        <SourceMixBar
                          provenance={resource.provenance}
                          abbreviate
                        />
                      )}
                    </Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {isFetching && (
        <div role="status" className="absolute inset-0 flex justify-center">
          <span className="sr-only">Updating resources...</span>
          {/* Sticks toward mid-screen but stays inside the table, so a table
              taller than the screen never hides it. Keep the top margin small:
              spinner plus margin must fit a one-row table, or it pokes out. */}
          <span
            aria-hidden="true"
            className="sticky top-[calc(50vh-1rem)] mt-8 h-8 w-8 animate-spin rounded-full border-2 border-line border-t-ink-muted motion-reduce:animate-none"
          />
        </div>
      )}
    </div>
  );
}
