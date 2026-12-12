import { FileText } from "lucide-react";
import { Popover } from "radix-ui";

import type { Citation } from "@/lib/api-types";

import { citationLabel } from "./citations";

/** A small numbered chip in the answer. Click it to see the exact passage it came from. */
export function SourceChip({ number, citation }: { number: number; citation?: Citation }) {
  const chipClass =
    "mx-0.5 inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-md px-1 align-[2px] text-[11px] leading-none font-semibold tabular-nums";

  if (!citation) {
    // Still streaming (sources arrive at the end), or the model cited a number that doesn't exist
    return <span className={`${chipClass} bg-muted text-muted-foreground`}>{number}</span>;
  }

  return (
    <Popover.Root>
      <Popover.Trigger
        className={`${chipClass} bg-accent text-accent-foreground transition-colors outline-none hover:bg-primary hover:text-primary-foreground focus-visible:ring-2 focus-visible:ring-ring`}
        aria-label={`Source ${number}: ${citationLabel(citation)}`}
      >
        {number}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          side="top"
          align="start"
          sideOffset={6}
          collisionPadding={16}
          className="z-50 w-80 rounded-xl border bg-surface p-4 text-sm shadow-xl outline-none"
        >
          <SourceDetails number={number} citation={citation} />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

export function SourceDetails({ number, citation }: { number: number; citation: Citation }) {
  return (
    <div>
      <div className="flex items-start gap-2.5">
        <span className="grid size-6 shrink-0 place-items-center rounded-md bg-accent text-xs font-semibold text-accent-foreground">
          {number}
        </span>
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 truncate font-medium">
            <FileText className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
            <span className="truncate">{citation.filename}</span>
          </p>
          {citation.page_number && (
            <p className="text-xs text-muted-foreground">Page {citation.page_number}</p>
          )}
        </div>
      </div>
      <blockquote className="mt-3 border-l-2 border-primary/40 pl-3 text-[13px] leading-relaxed text-muted-foreground">
        {citation.snippet}
        {citation.snippet.length >= 240 && "…"}
      </blockquote>
    </div>
  );
}
