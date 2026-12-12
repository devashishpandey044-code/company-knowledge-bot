import { useQuery } from "@tanstack/react-query";

import { Progress } from "@/components/ui/progress";
import { api } from "@/lib/api-client";
import type { Usage } from "@/lib/api-types";

function formatReset(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.max(1, Math.round((seconds % 3600) / 60));
  return hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
}

/** Today's company-wide AI question quota, shown at the bottom of the sidebar. */
export function UsageMeter() {
  const { data } = useQuery({
    queryKey: ["usage"],
    queryFn: () => api<Usage>("/usage"),
    refetchInterval: 60_000,
  });
  if (!data) return null;

  const percent = data.daily_limit ? (data.questions_used / data.daily_limit) * 100 : 0;
  return (
    <div className="rounded-lg border bg-surface p-3">
      <div className="flex items-baseline justify-between text-xs">
        <span className="font-medium">AI questions today</span>
        <span className="text-muted-foreground tabular-nums">
          {data.questions_used} / {data.daily_limit}
        </span>
      </div>
      <Progress value={percent} className="mt-2" />
      <p className="mt-2 text-[11px] text-muted-foreground">
        Resets in {formatReset(data.resets_in_seconds)}
      </p>
    </div>
  );
}
