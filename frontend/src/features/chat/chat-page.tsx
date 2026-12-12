import { useQueryClient } from "@tanstack/react-query";
import { History, MessageSquareOff, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api-client";

import { conversationsKey, createConversation, useConversation } from "./chat-api";
import { Composer } from "./composer";
import { ConversationList } from "./conversation-list";
import { EmptyChat } from "./empty-chat";
import {
  AssistantMessage,
  ErrorMessage,
  SearchingMessage,
  StoppedMessage,
  StreamingMessage,
  UserMessage,
} from "./messages";
import { useChatStream } from "./use-chat-stream";

export function ChatPage() {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { turn, send, stop, reset, busy } = useChatStream();
  const conversation = useConversation(conversationId);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const justCreated = useRef<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const pinnedToBottom = useRef(true);

  // Opening another chat cancels any answer still streaming in this one
  useEffect(() => {
    if (conversationId !== justCreated.current) reset();
    justCreated.current = null;
  }, [conversationId, reset]);

  // Follow the answer as it streams, unless the reader has scrolled up to read
  useLayoutEffect(() => {
    const element = scroller.current;
    if (element && pinnedToBottom.current) element.scrollTop = element.scrollHeight;
  }, [turn, conversation.data]);

  const onScroll = () => {
    const element = scroller.current;
    if (!element) return;
    pinnedToBottom.current = element.scrollHeight - element.scrollTop - element.clientHeight < 80;
  };

  const ask = async (question: string) => {
    pinnedToBottom.current = true;
    let id = conversationId;
    if (!id) {
      setCreating(true);
      try {
        id = (await createConversation()).id;
      } catch {
        toast.error("Couldn't start a new chat. Try again.");
        return;
      } finally {
        setCreating(false);
      }
      justCreated.current = id;
      void queryClient.invalidateQueries({ queryKey: conversationsKey });
      navigate(`/chat/${id}`);
    }
    void send(id, question);
  };

  const notFound = conversation.error instanceof ApiError && conversation.error.status === 404;
  const messages = conversation.data?.messages ?? [];
  const showEmpty = !conversationId && !turn;
  const savedTitle = conversation.data?.title;
  // A new chat is named after its first question as soon as it's asked
  const title =
    turn && (!conversationId || savedTitle === "New chat") && messages.length === 0
      ? turn.question
      : conversationId
        ? (savedTitle ?? "")
        : "New chat";

  return (
    <div className="flex h-[calc(100dvh-3.5rem)] lg:h-dvh">
      <aside className="hidden w-72 shrink-0 border-r bg-sidebar/60 md:block">
        <ConversationList />
      </aside>

      <section className="flex min-w-0 flex-1 flex-col" aria-label="Chat">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b px-4">
          <Dialog.Root open={historyOpen} onOpenChange={setHistoryOpen}>
            <Dialog.Trigger asChild>
              <Button
                variant="ghost"
                size="icon-sm"
                className="md:hidden"
                aria-label="Chat history"
              >
                <History />
              </Button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-40 bg-black/40" />
              <Dialog.Content className="fixed inset-y-0 left-0 z-50 w-80 max-w-[85vw] border-r bg-sidebar shadow-xl outline-none">
                <Dialog.Title className="sr-only">Chat history</Dialog.Title>
                <Dialog.Close asChild>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    className="absolute top-3.5 right-3"
                    aria-label="Close"
                  >
                    <X />
                  </Button>
                </Dialog.Close>
                <div className="h-full pt-10">
                  <ConversationList onNavigate={() => setHistoryOpen(false)} />
                </div>
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          {conversation.isPending && conversationId ? (
            <Skeleton className="h-4 w-48" />
          ) : (
            <h1 className="truncate text-sm font-medium">{title}</h1>
          )}
        </header>

        <div ref={scroller} onScroll={onScroll} className="min-h-0 flex-1 overflow-y-auto">
          {notFound ? (
            <div className="flex flex-col items-center px-6 pt-[15vh] text-center">
              <MessageSquareOff className="size-6 text-muted-foreground" aria-hidden />
              <p className="mt-3 font-medium">This chat doesn&apos;t exist</p>
              <p className="mt-1 text-sm text-muted-foreground">
                It may have been deleted, or it belongs to someone else.
              </p>
              <Button asChild variant="secondary" className="mt-5">
                <Link to="/chat">Start a new chat</Link>
              </Button>
            </div>
          ) : showEmpty ? (
            <EmptyChat />
          ) : (
            <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-4 py-8">
              {conversationId && conversation.isPending && (
                <div className="space-y-6">
                  <Skeleton className="ml-auto h-10 w-2/3 rounded-2xl" />
                  <Skeleton className="h-24 w-full" />
                </div>
              )}
              {messages.map((message) =>
                message.role === "user" ? (
                  <UserMessage key={message.id} content={message.content} />
                ) : (
                  <AssistantMessage
                    key={message.id}
                    content={message.content}
                    citations={message.citations}
                    answered={message.answered}
                  />
                ),
              )}
              {turn && (
                <>
                  <UserMessage content={turn.question} />
                  {turn.status === "searching" && <SearchingMessage />}
                  {turn.status === "streaming" && <StreamingMessage content={turn.answer} />}
                  {turn.status === "stopped" && <StoppedMessage content={turn.answer} />}
                  {turn.status === "error" && (
                    <ErrorMessage
                      message={turn.error ?? "Something went wrong."}
                      onRetry={() => void ask(turn.question)}
                    />
                  )}
                </>
              )}
            </div>
          )}
        </div>

        <div className="shrink-0 px-4 pt-2 pb-4">
          <Composer
            onSend={(question) => void ask(question)}
            onStop={stop}
            busy={busy || creating}
            disabled={notFound}
            autoFocus
          />
        </div>
      </section>
    </div>
  );
}
