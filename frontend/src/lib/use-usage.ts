import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type { Usage } from "@/lib/api-types";

export const usageKey = ["usage"] as const;

/** Today's company-wide AI question quota. Refreshes every minute. */
export function useUsage() {
  return useQuery({
    queryKey: usageKey,
    queryFn: () => api<Usage>("/usage"),
    refetchInterval: 60_000,
  });
}

export function formatResetTime(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.max(1, Math.round((seconds % 3600) / 60));
  return hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
}
