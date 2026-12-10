import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useResource } from "../hooks/useResources";
import FetchButton from "./FetchButton";
import ClearCacheButton from "./ClearCacheButton";
import JsonView from "./JsonView";
import Input from "./Input";
import { resourceQueries } from "../queries/resources";
import { useConfig } from "../config/useConfig";

export default function ResourceView({
  className = "",
  endpoint,
  initialID = null,
  showControls = true,
}) {
  const config = useConfig();
  const queryClient = useQueryClient();
  const [inputId, setInputId] = useState(1);
  const id = initialID ?? inputId;
  // Embedded mode (showControls=false, given a known id) loads right away;
  // interactive mode waits for the user to click Fetch / press Enter, which
  // call refetch() directly below — refetch() always runs regardless of
  // `enabled`, so those still work while this stays false.
  const autoFetch = !showControls && initialID != null;
  const { data, isLoading, isError, error, refetch } = useResource(
    endpoint,
    id,
    autoFetch,
  );

  const handleClear = (id) => {
    queryClient.resetQueries({
      queryKey: resourceQueries.view(config, endpoint, id).queryKey,
    });
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter") {
      refetch();
    }
  };
  const headingClass = showControls
    ? "mb-3 text-2xl font-semibold tracking-tight text-ink"
    : "mb-3 text-lg font-semibold text-ink";
  const emptyMessage = showControls
    ? "No resource loaded. Click the button above to fetch a resource."
    : "Resource evidence has not loaded.";

  return (
    <div className={`mx-auto max-w-4xl ${className}`}>
      <h1 className={headingClass}>
        {showControls ? "Resource ID: " : "Resource #"}
        <span className="font-mono text-[0.85em] font-medium">{id}</span>
      </h1>
      {showControls && (
        <div className="pb-4 font-mono text-xs text-ink-muted">
          {config.apiV2BaseUrl}/{endpoint}
        </div>
      )}

      {showControls && (
        <div className="mb-6 flex flex-wrap gap-2">
          <Input
            type="number"
            value={inputId}
            onChange={(e) => setInputId(Number(e.target.value))}
            onKeyDown={handleKeyDown}
            min={1}
            max={1000}
            className="w-24"
          />
          <FetchButton onFetch={() => refetch()} isLoading={isLoading} />
          <ClearCacheButton
            onClear={() => handleClear(id)}
            disabled={!data && !error}
          />
        </div>
      )}

      <JsonView
        data={data}
        isLoading={isLoading}
        isError={isError}
        error={error}
        message={emptyMessage}
      />
    </div>
  );
}
