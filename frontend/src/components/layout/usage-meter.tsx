import { Progress } from "@/components/ui/progress";
import { formatResetTime, useUsage } from "@/lib/use-usage";

/** Today's company-wide AI question quota, shown at the bottom of the sidebar. */
export function UsageMeter() {
  const { data } = useUsage();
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
        Resets in {formatResetTime(data.resets_in_seconds)}
      </p>
    </div>
  );
}
