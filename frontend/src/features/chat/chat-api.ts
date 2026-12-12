import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, api, apiFetch } from "@/lib/api-client";
import type { Citation, ConversationDetail, ConversationSummary } from "@/lib/api-types";
import { createSseParser } from "@/lib/sse";

export const conversationsKey = ["conversations"] as const;
export const conversationKey = (id: string) => ["conversations", id] as const;

export function useConversations() {
  return useQuery({
    queryKey: conversationsKey,
    queryFn: () => api<ConversationSummary[]>("/conversations"),
  });
}

export function useConversation(id: string | undefined) {
  return useQuery({
    queryKey: conversationKey(id ?? "new"),
    queryFn: () => api<ConversationDetail>(`/conversations/${id}`),
    enabled: Boolean(id),
  });
}

export function createConversation(): Promise<ConversationSummary> {
  return api<ConversationSummary>("/conversations", { method: "POST", json: {} });
}

export function useDeleteConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/conversations/${id}`, { method: "DELETE" }),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: conversationKey(id) });
      return queryClient.invalidateQueries({ queryKey: conversationsKey });
    },
  });
}

export interface DoneEvent {
  message_id: string;
  answered: boolean;
  citations: Citation[];
}

export interface StreamHandlers {
  onToken: (text: string) => void;
  onDone: (done: DoneEvent) => void;
  onError: (detail: string) => void;
}

/** Send a question and read the answer as it streams in (Server-Sent Events). */
export async function streamMessage(
  conversationId: string,
  question: string,
  signal: AbortSignal,
  handlers: StreamHandlers,
): Promise<void> {
  const response = await apiFetch(`/conversations/${conversationId}/messages`, {
    method: "POST",
    json: { question },
    headers: { Accept: "text/event-stream" },
    signal,
  });
  if (!response.body) throw new ApiError(0, "This browser can't read streamed answers.");

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = createSseParser();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    for (const event of parser.push(value)) {
      const data: unknown = JSON.parse(event.data);
      if (event.event === "token") handlers.onToken((data as { text: string }).text);
      else if (event.event === "done") handlers.onDone(data as DoneEvent);
      else if (event.event === "error") handlers.onError((data as { detail: string }).detail);
    }
  }
}
