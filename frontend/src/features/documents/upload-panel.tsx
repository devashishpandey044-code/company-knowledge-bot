import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CircleAlert, FileUp, X } from "lucide-react";
import { useCallback, useId, useRef, useState, type DragEvent, type RefObject } from "react";

import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { ApiError } from "@/lib/api-client";
import { cn, formatBytes } from "@/lib/utils";

import {
  ACCEPTED_EXTENSIONS,
  MAX_UPLOAD_MB,
  documentsKey,
  uploadDocument,
  validateFile,
} from "./documents-api";

interface UploadItem {
  key: string;
  file: File;
  progress: number;
  state: "uploading" | "done" | "error";
  error?: string;
}

function uploadErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) return "Already uploaded.";
    return error.message;
  }
  return "Upload failed.";
}

/** Drag-and-drop (or click) upload with per-file progress and clear errors. */
export function UploadPanel({ inputRef }: { inputRef: RefObject<HTMLInputElement | null> }) {
  const queryClient = useQueryClient();
  const [items, setItems] = useState<UploadItem[]>([]);
  const [dragging, setDragging] = useState(false);
  const dragDepth = useRef(0);
  const inputId = useId();

  const update = (key: string, patch: Partial<UploadItem>) =>
    setItems((current) => current.map((item) => (item.key === key ? { ...item, ...patch } : item)));

  const startUploads = useCallback(
    (files: File[]) => {
      const added: UploadItem[] = files.map((file) => {
        const error = validateFile(file);
        return {
          key: crypto.randomUUID(),
          file,
          progress: 0,
          state: error ? "error" : "uploading",
          error: error ?? undefined,
        };
      });
      setItems((current) => [...added, ...current]);

      for (const item of added.filter((entry) => entry.state === "uploading")) {
        uploadDocument(item.file, (fraction) => update(item.key, { progress: fraction * 100 }))
          .then(() => {
            update(item.key, { state: "done", progress: 100 });
            void queryClient.invalidateQueries({ queryKey: documentsKey });
            setTimeout(
              () => setItems((current) => current.filter((entry) => entry.key !== item.key)),
              2500,
            );
          })
          .catch((error: unknown) =>
            update(item.key, { state: "error", error: uploadErrorMessage(error) }),
          );
      }
    },
    [queryClient],
  );

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    dragDepth.current = 0;
    setDragging(false);
    startUploads(Array.from(event.dataTransfer.files));
  };

  return (
    <div className="space-y-3">
      <label
        htmlFor={inputId}
        onDragEnter={(event) => {
          event.preventDefault();
          dragDepth.current += 1;
          setDragging(true);
        }}
        onDragLeave={() => {
          dragDepth.current -= 1;
          if (dragDepth.current === 0) setDragging(false);
        }}
        onDragOver={(event) => event.preventDefault()}
        onDrop={onDrop}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed bg-surface px-6 py-8 text-center transition-colors hover:border-primary/50 hover:bg-accent/40 focus-within:ring-2 focus-within:ring-ring",
          dragging && "border-primary bg-accent/60",
        )}
      >
        <span className="grid size-10 place-items-center rounded-full bg-accent text-accent-foreground">
          <FileUp className="size-5" aria-hidden />
        </span>
        <span className="mt-3 text-sm font-medium">
          {dragging ? "Drop to upload" : "Drop files here, or click to browse"}
        </span>
        <span className="mt-1 text-xs text-muted-foreground">
          PDF, DOCX, TXT or Markdown · up to {MAX_UPLOAD_MB} MB each
        </span>
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          multiple
          accept={ACCEPTED_EXTENSIONS.join(",")}
          className="sr-only"
          onChange={(event) => {
            startUploads(Array.from(event.target.files ?? []));
            event.target.value = ""; // allow choosing the same file again
          }}
        />
      </label>

      {items.length > 0 && (
        <ul className="divide-y rounded-xl border bg-surface" aria-label="Uploads">
          {items.map((item) => (
            <li key={item.key} className="flex items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="truncate font-medium">{item.file.name}</span>
                  <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
                    {formatBytes(item.file.size)}
                  </span>
                </div>
                {item.state === "uploading" && <Progress value={item.progress} className="mt-2" />}
                {item.state === "error" && (
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-destructive">
                    <CircleAlert className="size-3.5" aria-hidden /> {item.error}
                  </p>
                )}
                {item.state === "done" && (
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-success">
                    <CheckCircle2 className="size-3.5" aria-hidden /> Uploaded, processing now
                  </p>
                )}
              </div>
              {item.state === "error" && (
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Dismiss ${item.file.name}`}
                  onClick={() =>
                    setItems((current) => current.filter((entry) => entry.key !== item.key))
                  }
                >
                  <X />
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
