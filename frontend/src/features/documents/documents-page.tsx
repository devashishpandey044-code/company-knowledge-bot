import { FileSearch, FileText, RefreshCw, Search, Upload } from "lucide-react";
import { useMemo, useRef, useState } from "react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { canManage as canManageDocuments, useAuth } from "@/features/auth/auth-context";
import type { DocumentItem, DocumentStatus } from "@/lib/api-types";
import { cn } from "@/lib/utils";

import { useDocuments } from "./documents-api";
import { DocumentsTable } from "./documents-table";
import { UploadPanel } from "./upload-panel";

type Filter = "all" | "ready" | "in_progress" | "failed";

const FILTERS: { value: Filter; label: string; statuses: DocumentStatus[] }[] = [
  { value: "all", label: "All", statuses: ["queued", "processing", "ready", "failed"] },
  { value: "ready", label: "Ready", statuses: ["ready"] },
  { value: "in_progress", label: "In progress", statuses: ["queued", "processing"] },
  { value: "failed", label: "Failed", statuses: ["failed"] },
];

function count(documents: DocumentItem[], statuses: DocumentStatus[]): number {
  return documents.filter((document) => statuses.includes(document.status)).length;
}

export function DocumentsPage() {
  const { user } = useAuth();
  const canManage = canManageDocuments(user);
  const { data: documents, isPending, isError, refetch, isRefetching } = useDocuments();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const fileInput = useRef<HTMLInputElement>(null);

  const visible = useMemo(() => {
    const statuses = FILTERS.find((entry) => entry.value === filter)?.statuses ?? [];
    const needle = query.trim().toLowerCase();
    return (documents ?? []).filter(
      (document) =>
        statuses.includes(document.status) && document.filename.toLowerCase().includes(needle),
    );
  }, [documents, filter, query]);

  return (
    <PageContainer>
      <div className="space-y-6">
        <PageHeader
          title="Documents"
          description="Everything your assistant can answer from. Only your company can see these."
          actions={
            canManage && (
              <Button onClick={() => fileInput.current?.click()}>
                <Upload /> Upload
              </Button>
            )
          }
        />

        {canManage && <UploadPanel inputRef={fileInput} />}

        {isPending && <TableSkeleton />}

        {isError && (
          <div className="flex flex-col items-center rounded-xl border bg-surface px-6 py-12 text-center">
            <p className="text-sm font-medium">Couldn&apos;t load documents</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Check your connection and try again.
            </p>
            <Button
              variant="secondary"
              className="mt-4"
              loading={isRefetching}
              onClick={() => void refetch()}
            >
              <RefreshCw /> Try again
            </Button>
          </div>
        )}

        {documents && documents.length === 0 && <EmptyState canManage={canManage} />}

        {documents && documents.length > 0 && (
          <div className="space-y-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div
                role="tablist"
                aria-label="Filter by status"
                className="inline-flex rounded-lg border bg-muted/60 p-0.5"
              >
                {FILTERS.map((entry) => (
                  <button
                    key={entry.value}
                    role="tab"
                    aria-selected={filter === entry.value}
                    onClick={() => setFilter(entry.value)}
                    className={cn(
                      "rounded-md px-3 py-1.5 text-xs font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      filter === entry.value
                        ? "bg-surface text-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground",
                    )}
                  >
                    {entry.label}
                    <span className="ml-1.5 text-muted-foreground tabular-nums">
                      {count(documents, entry.statuses)}
                    </span>
                  </button>
                ))}
              </div>
              <div className="relative sm:w-64">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search by name"
                  aria-label="Search documents by name"
                  className="pl-9"
                />
              </div>
            </div>

            {visible.length > 0 ? (
              <DocumentsTable documents={visible} canManage={canManage} />
            ) : (
              <div className="flex flex-col items-center rounded-xl border bg-surface px-6 py-12 text-center">
                <FileSearch className="size-6 text-muted-foreground" aria-hidden />
                <p className="mt-3 text-sm font-medium">No matching documents</p>
                <p className="mt-1 text-sm text-muted-foreground">Try another name or filter.</p>
              </div>
            )}
          </div>
        )}
      </div>
    </PageContainer>
  );
}

function EmptyState({ canManage }: { canManage: boolean }) {
  return (
    <div className="flex flex-col items-center rounded-xl border bg-surface px-6 py-14 text-center">
      <span className="grid size-12 place-items-center rounded-full bg-muted text-muted-foreground">
        <FileText className="size-5" aria-hidden />
      </span>
      <p className="mt-4 font-medium">No documents yet</p>
      <p className="mt-1 max-w-sm text-sm text-muted-foreground">
        {canManage
          ? "Upload your handbooks, policies and guides above. They become searchable within seconds."
          : "An admin hasn't uploaded any documents yet. Once they do, you can ask questions about them."}
      </p>
    </div>
  );
}

function TableSkeleton() {
  return (
    <div className="space-y-3 rounded-xl border bg-surface p-4" aria-label="Loading documents">
      {Array.from({ length: 4 }, (_, index) => (
        <div key={index} className="flex items-center gap-3">
          <Skeleton className="size-8" />
          <Skeleton className="h-4 flex-1" />
          <Skeleton className="h-5 w-20 rounded-full" />
          <Skeleton className="hidden h-4 w-16 sm:block" />
        </div>
      ))}
    </div>
  );
}
