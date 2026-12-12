import { Check, CircleAlert, Copy, RotateCcw, SearchX, Square } from "lucide-react";
import { useState, type ReactNode } from "react";

import { LogoMark } from "@/components/layout/logo";
import { Button } from "@/components/ui/button";
import type { Citation } from "@/lib/api-types";

import { AnswerMarkdown } from "./answer-markdown";
import { citationLabel } from "./citations";
import { SourceDetails } from "./source-chip";

export function UserMessage({ content }: { content: string }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[85%] rounded-2xl rounded-br-md bg-accent px-4 py-2.5 text-[15px] leading-relaxed whitespace-pre-wrap text-foreground">
        {content}
      </div>
    </div>
  );
}

function AssistantFrame({ children, busy }: { children: ReactNode; busy?: boolean }) {
  return (
    <div className="flex gap-3" aria-busy={busy || undefined}>
      <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full border bg-surface">
        <LogoMark className="size-5" />
      </span>
      <div className="min-w-0 flex-1 pt-1">{children}</div>
    </div>
  );
}

export function SearchingMessage() {
  return (
    <AssistantFrame busy>
      <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
        <span className="flex gap-1" aria-hidden>
          <span className="size-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.3s]" />
          <span className="size-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.15s]" />
          <span className="size-1.5 animate-bounce rounded-full bg-primary" />
        </span>
        Searching your documents…
      </p>
    </AssistantFrame>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        });
      }}
    >
      {copied ? <Check /> : <Copy />}
      {copied ? "Copied" : "Copy"}
    </Button>
  );
}

function Sources({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="mt-4">
      <p className="text-xs font-medium text-muted-foreground">Sources</p>
      <ul className="mt-2 grid gap-2 sm:grid-cols-2">
        {citations.map((citation) => (
          <li key={citation.number}>
            <button
              type="button"
              onClick={() => setOpen(open === citation.number ? null : citation.number)}
              aria-expanded={open === citation.number}
              className="w-full rounded-lg border bg-surface p-3 text-left transition-colors outline-none hover:border-primary/40 hover:bg-accent/40 focus-visible:ring-2 focus-visible:ring-ring"
            >
              {open === citation.number ? (
                <SourceDetails number={citation.number} citation={citation} />
              ) : (
                <span className="flex items-center gap-2.5">
                  <span className="grid size-6 shrink-0 place-items-center rounded-md bg-accent text-xs font-semibold text-accent-foreground">
                    {citation.number}
                  </span>
                  <span className="min-w-0 truncate text-sm">{citationLabel(citation)}</span>
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function AssistantMessage({
  content,
  citations,
  answered,
}: {
  content: string;
  citations: Citation[];
  answered: boolean | null;
}) {
  if (answered === false) {
    return (
      <AssistantFrame>
        <div className="rounded-xl border bg-muted/50 p-4">
          <p className="flex items-center gap-2 text-sm font-medium">
            <SearchX className="size-4 text-muted-foreground" aria-hidden />
            Not found in your documents
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            Cairn only answers from your company&apos;s documents, so it won&apos;t guess. Try
            rephrasing, or ask an admin to upload a document that covers this.
          </p>
        </div>
      </AssistantFrame>
    );
  }
  return (
    <AssistantFrame>
      <AnswerMarkdown text={content} citations={citations} />
      {citations.length > 0 && <Sources citations={citations} />}
      <div className="mt-2 -ml-3">
        <CopyButton text={content} />
      </div>
    </AssistantFrame>
  );
}

export function StreamingMessage({ content }: { content: string }) {
  return (
    <AssistantFrame busy>
      <div className="streaming-caret">
        <AnswerMarkdown text={content} citations={[]} />
      </div>
    </AssistantFrame>
  );
}

export function StoppedMessage({ content }: { content: string }) {
  return (
    <AssistantFrame>
      {content && <AnswerMarkdown text={content} citations={[]} />}
      <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground">
        <Square className="size-3" aria-hidden /> Stopped. This answer wasn&apos;t saved.
      </p>
    </AssistantFrame>
  );
}

export function ErrorMessage({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <AssistantFrame>
      <div
        role="alert"
        className="flex flex-col items-start gap-3 rounded-xl border border-destructive/25 bg-destructive/8 p-4 sm:flex-row sm:items-center sm:justify-between"
      >
        <p className="flex items-start gap-2 text-sm text-destructive">
          <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          {message}
        </p>
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RotateCcw /> Try again
        </Button>
      </div>
    </AssistantFrame>
  );
}
