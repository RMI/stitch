import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useConfig } from "../config/useConfig";
import {
  DEMO_ACCESS_OPTIONS,
  getDemoAccess,
  setDemoAccess,
} from "../auth/demoAccess";

// SFW spike: "Viewing as" control for demoing licensed-source hiding. Shown
// only when the API reports auth disabled, the only mode that honours it.
export default function DemoAccessSwitcher() {
  const config = useConfig();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState(() => getDemoAccess().key);

  const { data: authDisabled } = useQuery({
    queryKey: ["health", "details", "auth-disabled"],
    queryFn: async () => {
      // /health/details answers 503 with the same JSON body when degraded.
      const response = await fetch(`${config.apiBaseUrl}/health/details`, {
        headers: { Accept: "application/json" },
      });
      const payload = await response.json();
      return payload?.auth?.disabled === true;
    },
    staleTime: Infinity,
  });

  if (!authDisabled) {
    return null;
  }

  function handleChange(event) {
    const key = event.target.value;
    setDemoAccess(key);
    setSelected(key);
    // Every cached response was fetched under the previous access; refetch
    // them all (permissions included) under the new one.
    queryClient.invalidateQueries();
  }

  return (
    <label className="flex min-w-0 items-center gap-2 font-normal">
      <span className="shrink-0">Viewing as</span>
      <select
        value={selected}
        onChange={handleChange}
        className="min-w-0 rounded-md border border-white/30 bg-bluespruce px-2 py-1 text-sm font-semibold text-white shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-white/70"
      >
        {DEMO_ACCESS_OPTIONS.map((option) => (
          <option key={option.key} value={option.key}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
