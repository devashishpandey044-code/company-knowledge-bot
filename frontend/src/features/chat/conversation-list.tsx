import { MessageSquare, MoreHorizontal, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { NavLink, useNavigate, useParams } from "react-router";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import type { ConversationSummary } from "@/lib/api-types";
import { cn } from "@/lib/utils";

import { useConversations, useDeleteConversation } from "./chat-api";

function groupByDate(conversations: ConversationSummary[], now = new Date()) {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const day = 86_400_000;
  const groups: { label: string; items: ConversationSummary[] }[] = [
    { label: "Today", items: [] },
    { label: "Yesterday", items: [] },
    { label: "Previous 7 days", items: [] },
    { label: "Older", items: [] },
  ];
  for (const conversation of conversations) {
    const time = new Date(conversation.updated_at).getTime();
    const index =
      time >= startOfToday
        ? 0
        : time >= startOfToday - day
          ? 1
          : time >= startOfToday - 7 * day
            ? 2
            : 3;
    groups[index]?.items.push(conversation);
  }
  return groups.filter((group) => group.items.length > 0);
}

export function ConversationList({ onNavigate }: { onNavigate?: () => void }) {
  const { data, isPending, isError } = useConversations();
  const remove = useDeleteConversation();
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const [toDelete, setToDelete] = useState<ConversationSummary | null>(null);

  const confirmDelete = () => {
    if (!toDelete) return;
    remove.mutate(toDelete.id, {
      onSuccess: () => {
        if (toDelete.id === conversationId) navigate("/chat");
        setToDelete(null);
        toast.success("Chat deleted");
      },
      onError: () => toast.error("Couldn't delete the chat. Try again."),
    });
  };

  return (
    <div className="flex h-full flex-col">
      <div className="p-3">
        <Button
          variant="secondary"
          className="w-full justify-start"
          onClick={() => {
            navigate("/chat");
            onNavigate?.();
          }}
        >
          <Plus /> New chat
        </Button>
      </div>

      <nav aria-label="Chat history" className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
        {isPending && (
          <div className="space-y-2 pt-2">
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton key={index} className="h-8" />
            ))}
          </div>
        )}
        {isError && (
          <p className="px-2 pt-2 text-sm text-muted-foreground">Couldn&apos;t load chats.</p>
        )}
        {data?.length === 0 && (
          <div className="flex flex-col items-center px-4 pt-10 text-center">
            <MessageSquare className="size-5 text-muted-foreground" aria-hidden />
            <p className="mt-2 text-sm text-muted-foreground">Your chats will appear here.</p>
          </div>
        )}
        {data &&
          groupByDate(data).map((group) => (
            <div key={group.label} className="mt-3 first:mt-0">
              <p className="px-2 pb-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
                {group.label}
              </p>
              <ul className="space-y-0.5">
                {group.items.map((conversation) => (
                  <li key={conversation.id} className="group relative">
                    <NavLink
                      to={`/chat/${conversation.id}`}
                      onClick={onNavigate}
                      className={({ isActive }) =>
                        cn(
                          "block truncate rounded-md py-2 pr-9 pl-2.5 text-sm transition-colors",
                          isActive
                            ? "bg-surface font-medium text-foreground shadow-xs ring-1 ring-border"
                            : "text-muted-foreground hover:bg-muted hover:text-foreground",
                        )
                      }
                      title={conversation.title}
                    >
                      {conversation.title}
                    </NavLink>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          className="absolute top-0.5 right-0.5 size-7 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100"
                          aria-label={`Options for ${conversation.title}`}
                        >
                          <MoreHorizontal />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem destructive onSelect={() => setToDelete(conversation)}>
                          <Trash2 /> Delete chat
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </li>
                ))}
              </ul>
            </div>
          ))}
      </nav>

      <ConfirmDialog
        open={toDelete !== null}
        onOpenChange={(open) => !open && setToDelete(null)}
        title="Delete chat?"
        description={
          <>
            <span className="font-medium text-foreground">{toDelete?.title}</span> and all its
            messages will be deleted. This can&apos;t be undone.
          </>
        }
        confirmLabel="Delete chat"
        onConfirm={confirmDelete}
        loading={remove.isPending}
      />
    </div>
  );
}
