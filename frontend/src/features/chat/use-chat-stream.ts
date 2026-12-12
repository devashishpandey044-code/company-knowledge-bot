import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api-client";
import type { ChatMessage, Citation, ConversationDetail } from "@/lib/api-types";
import { usageKey } from "@/lib/use-usage";

import { conversationKey, conversationsKey, streamMessage } from "./chat-api";

/** The question being answered right now (not saved until the answer finishes). */
export interface PendingTurn {
  question: string;
  answer: string;
  status: "searching" | "streaming" | "error" | "stopped";
  error?: string;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 429) return error.message; // the server explains which limit
    if (error.status === 404) return "This conversation no longer exists.";
    return error.message;
  }
  return "Can't reach Cairn. Check your connection and try again.";
}

export function useChatStream() {
  const queryClient = useQueryClient();
  const [turn, setTurn] = useState<PendingTurn | null>(null);
  const controller = useRef<AbortController | null>(null);

  useEffect(() => () => controller.current?.abort(), []);

  const stop = useCallback(() => controller.current?.abort(), []);

  const reset = useCallback(() => {
    controller.current?.abort();
    setTurn(null);
  }, []);

  const send = useCallback(
    async (conversationId: string, question: string) => {
      controller.current?.abort();
      const current = new AbortController();
      controller.current = current;
      setTurn({ question, answer: "", status: "searching" });

      // The answer so far, kept outside React state so finishing can read it directly
      let answer = "";

      const finish = (citations: Citation[], answered: boolean, messageId: string) => {
        // Move the finished turn into the saved conversation in one step (no flicker)
        const now = new Date().toISOString();
        const messages: ChatMessage[] = [
          {
            id: `${messageId}-question`,
            role: "user",
            content: question,
            citations: [],
            answered: null,
            created_at: now,
          },
          {
            id: messageId,
            role: "assistant",
            content: answer.trim(),
            citations,
            answered,
            created_at: now,
          },
        ];
        queryClient.setQueryData<ConversationDetail>(conversationKey(conversationId), (old) =>
          old
            ? { ...old, messages: [...old.messages, ...messages] }
            : { id: conversationId, title: question, created_at: now, updated_at: now, messages },
        );
        setTurn(null);
        void queryClient.invalidateQueries({ queryKey: conversationsKey });
        void queryClient.invalidateQueries({ queryKey: conversationKey(conversationId) });
      };

      try {
        await streamMessage(conversationId, question, current.signal, {
          onToken: (text) => {
            answer += text;
            const soFar = answer;
            setTurn((pending) => pending && { ...pending, status: "streaming", answer: soFar });
          },
          onDone: (done) => finish(done.citations, done.answered, done.message_id),
          onError: (detail) =>
            setTurn((pending) => pending && { ...pending, status: "error", error: detail }),
        });
      } catch (error) {
        if (current.signal.aborted) {
          setTurn((pending) => pending && { ...pending, status: "stopped" });
        } else {
          setTurn(
            (pending) => pending && { ...pending, status: "error", error: errorMessage(error) },
          );
        }
      } finally {
        void queryClient.invalidateQueries({ queryKey: usageKey });
      }
    },
    [queryClient],
  );

  return {
    turn,
    send,
    stop,
    reset,
    busy: turn?.status === "searching" || turn?.status === "streaming",
  };
}
