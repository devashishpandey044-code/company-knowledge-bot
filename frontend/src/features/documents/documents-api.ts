import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, apiUpload } from "@/lib/api-client";
import type { DocumentItem } from "@/lib/api-types";

export const documentsKey = ["documents"] as const;

export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".txt", ".md"];
export const MAX_UPLOAD_MB = 25; // the server enforces the same limit

function isBusy(document: DocumentItem): boolean {
  return document.status === "queued" || document.status === "processing";
}

/** The company's documents. Polls every 2 s while any document is still being processed. */
export function useDocuments() {
  return useQuery({
    queryKey: documentsKey,
    queryFn: () => api<DocumentItem[]>("/documents"),
    refetchInterval: (query) => (query.state.data?.some(isBusy) ? 2000 : false),
  });
}

export function uploadDocument(
  file: File,
  onProgress: (fraction: number) => void,
): Promise<DocumentItem> {
  const form = new FormData();
  form.append("file", file);
  return apiUpload<DocumentItem>("/documents", form, onProgress);
}

export function useReprocessDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<DocumentItem>(`/documents/${id}/reprocess`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: documentsKey }),
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/documents/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: documentsKey }),
  });
}

/** Check a file before uploading: returns an error message, or null if it's fine. */
export function validateFile(file: File): string | null {
  const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
  if (!ACCEPTED_EXTENSIONS.includes(extension)) {
    return `Unsupported file type. Use ${ACCEPTED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) return "The file is empty.";
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) return `Larger than ${MAX_UPLOAD_MB} MB.`;
  return null;
}
