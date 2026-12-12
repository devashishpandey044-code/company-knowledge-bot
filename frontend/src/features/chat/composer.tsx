import { ArrowUp, Square } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const MAX_LENGTH = 2000; // the server accepts up to 2000 characters

export function Composer({
  onSend,
  onStop,
  busy,
  disabled = false,
  autoFocus = false,
}: {
  onSend: (question: string) => void;
  onStop: () => void;
  busy: boolean;
  disabled?: boolean;
  autoFocus?: boolean;
}) {
  const [value, setValue] = useState("");
  const textarea = useRef<HTMLTextAreaElement>(null);

  // Grow with the text, up to about eight lines
  useEffect(() => {
    const element = textarea.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 200)}px`;
  }, [value]);

  const question = value.trim();
  const canSend = question.length > 0 && !busy && !disabled;

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!canSend) return;
    onSend(question);
    setValue("");
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter sends; Shift+Enter starts a new line (and Enter while typing with an IME composes)
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <form onSubmit={submit} className="mx-auto w-full max-w-3xl">
      <div className="rounded-2xl border bg-surface shadow-sm transition-colors focus-within:border-ring focus-within:ring-2 focus-within:ring-ring/25">
        <label htmlFor="chat-input" className="sr-only">
          Ask a question
        </label>
        <textarea
          id="chat-input"
          ref={textarea}
          rows={1}
          value={value}
          maxLength={MAX_LENGTH}
          autoFocus={autoFocus}
          disabled={disabled}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Ask about your company's documents…"
          className="block max-h-[200px] w-full resize-none bg-transparent px-4 pt-3.5 pb-1 text-[15px] leading-relaxed outline-none placeholder:text-muted-foreground/70 disabled:opacity-50"
        />
        <div className="flex items-center justify-between gap-3 px-3 pb-3">
          <p
            className={cn(
              "pl-1 text-xs text-muted-foreground tabular-nums",
              value.length < MAX_LENGTH - 200 && "invisible",
            )}
          >
            {value.length} / {MAX_LENGTH}
          </p>
          {busy ? (
            <Button
              type="button"
              variant="secondary"
              size="icon-sm"
              onClick={onStop}
              aria-label="Stop answering"
            >
              <Square className="fill-current" />
            </Button>
          ) : (
            <Button type="submit" size="icon-sm" disabled={!canSend} aria-label="Send question">
              <ArrowUp />
            </Button>
          )}
        </div>
      </div>
      <p className="mt-2 text-center text-xs text-muted-foreground">
        Cairn answers only from your company&apos;s documents and cites every source.
      </p>
    </form>
  );
}
