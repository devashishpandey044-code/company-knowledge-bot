import { FileText, MoreHorizontal, RotateCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ApiError } from "@/lib/api-client";
import type { DocumentItem } from "@/lib/api-types";
import { formatBytes, formatRelativeTime } from "@/lib/utils";

import { useDeleteDocument, useReprocessDocument } from "./documents-api";
import { StatusBadge } from "./status-badge";

const TYPE_LABELS: Record<string, string> = {
  "application/pdf": "PDF",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "Word",
  "text/plain": "Text",
  "text/markdown": "Markdown",
};

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong.";
}

export function DocumentsTable({
  documents,
  canManage,
}: {
  documents: DocumentItem[];
  canManage: boolean;
}) {
  const reprocess = useReprocessDocument();
  const remove = useDeleteDocument();
  const [toDelete, setToDelete] = useState<DocumentItem | null>(null);

  const confirmDelete = () => {
    if (!toDelete) return;
    remove.mutate(toDelete.id, {
      onSuccess: () => {
        toast.success(`Deleted ${toDelete.filename}`);
        setToDelete(null);
      },
      onError: (error) => toast.error(errorText(error)),
    });
  };

  return (
    <>
      <div className="overflow-hidden rounded-xl border bg-surface shadow-xs">
        <table className="w-full text-sm">
          <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="w-full px-4 py-2.5 font-medium">
                Name
              </th>
              <th scope="col" className="px-4 py-2.5 font-medium">
                Status
              </th>
              <th
                scope="col"
                className="hidden px-4 py-2.5 text-right font-medium whitespace-nowrap md:table-cell"
              >
                Pages
              </th>
              <th
                scope="col"
                className="hidden px-4 py-2.5 text-right font-medium whitespace-nowrap md:table-cell"
              >
                Chunks
              </th>
              <th scope="col" className="hidden px-4 py-2.5 text-right font-medium sm:table-cell">
                Size
              </th>
              <th scope="col" className="hidden px-4 py-2.5 font-medium lg:table-cell">
                Added
              </th>
              {canManage && (
                <th scope="col" className="w-12 px-2 py-2.5">
                  <span className="sr-only">Actions</span>
                </th>
              )}
            </tr>
          </thead>
          <tbody className="divide-y">
            {documents.map((document) => (
              <tr key={document.id} className="transition-colors hover:bg-muted/40">
                <td className="max-w-0 px-4 py-3">
                  <div className="flex items-center gap-3">
                    <span className="grid size-8 shrink-0 place-items-center rounded-md bg-muted text-muted-foreground">
                      <FileText className="size-4" aria-hidden />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate font-medium" title={document.filename}>
                        {document.filename}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {TYPE_LABELS[document.content_type] ?? "File"}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <StatusBadge document={document} />
                </td>
                <td className="hidden whitespace-nowrap px-4 py-3 text-right text-muted-foreground tabular-nums md:table-cell">
                  {document.page_count ?? "—"}
                </td>
                <td className="hidden whitespace-nowrap px-4 py-3 text-right text-muted-foreground tabular-nums md:table-cell">
                  {document.chunk_count ?? "—"}
                </td>
                <td className="hidden whitespace-nowrap px-4 py-3 text-right text-muted-foreground tabular-nums sm:table-cell">
                  {formatBytes(document.size_bytes)}
                </td>
                <td className="hidden px-4 py-3 whitespace-nowrap text-muted-foreground lg:table-cell">
                  <time
                    dateTime={document.created_at}
                    title={new Date(document.created_at).toLocaleString()}
                  >
                    {formatRelativeTime(document.created_at)}
                  </time>
                </td>
                {canManage && (
                  <td className="px-2 py-3 text-right">
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Actions for ${document.filename}`}
                        >
                          <MoreHorizontal />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          disabled={document.status === "processing"}
                          onSelect={() =>
                            reprocess.mutate(document.id, {
                              onSuccess: () => toast.success("Processing again"),
                              onError: (error) => toast.error(errorText(error)),
                            })
                          }
                        >
                          <RotateCw /> Process again
                        </DropdownMenuItem>
                        <DropdownMenuSeparator />
                        <DropdownMenuItem destructive onSelect={() => setToDelete(document)}>
                          <Trash2 /> Delete
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ConfirmDialog
        open={toDelete !== null}
        onOpenChange={(open) => !open && setToDelete(null)}
        title="Delete document?"
        description={
          <>
            <span className="font-medium text-foreground">{toDelete?.filename}</span> and all its
            searchable content will be removed. Answers will no longer cite it. This can&apos;t be
            undone.
          </>
        }
        confirmLabel="Delete document"
        onConfirm={confirmDelete}
        loading={remove.isPending}
      />
    </>
  );
}
