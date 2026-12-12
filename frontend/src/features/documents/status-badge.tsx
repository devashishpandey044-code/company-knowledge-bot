import { CheckCircle2, CircleAlert, Clock, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Tooltip } from "@/components/ui/tooltip";
import type { DocumentItem } from "@/lib/api-types";

export function StatusBadge({ document }: { document: DocumentItem }) {
  switch (document.status) {
    case "ready":
      return (
        <Badge tone="success">
          <CheckCircle2 className="size-3" aria-hidden /> Ready
        </Badge>
      );
    case "processing":
      return (
        <Badge tone="info">
          <Loader2 className="size-3 animate-spin" aria-hidden /> Processing
        </Badge>
      );
    case "queued":
      return (
        <Badge tone="neutral">
          <Clock className="size-3" aria-hidden /> Queued
        </Badge>
      );
    case "failed":
      return (
        <Tooltip content={document.error_message ?? "Processing failed"}>
          <Badge tone="danger" tabIndex={0} className="cursor-help">
            <CircleAlert className="size-3" aria-hidden /> Failed
          </Badge>
        </Tooltip>
      );
  }
}
