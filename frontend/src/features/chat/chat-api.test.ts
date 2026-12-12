import { afterEach, describe, expect, it, vi } from "vitest";

import { setAccessToken } from "@/lib/api-client";

import { streamMessage } from "./chat-api";

function sseResponse(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

describe("streamMessage", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("passes tokens, then the citations, to the handlers", async () => {
    setAccessToken("token");
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          sseResponse([
            'event: token\ndata: {"text":"Every employee "}\n\nevent: tok',
            'en\ndata: {"text":"gets 12 days [1]."}\n\n',
            'event: done\ndata: {"message_id":"m1","answered":true,"citations":[{"number":1,"chunk_id":"c","document_id":"d","filename":"leave.pdf","page_number":2,"snippet":"12 days"}]}\n\n',
          ]),
        ),
    );
    const tokens: string[] = [];
    const onDone = vi.fn();

    await streamMessage("conversation-1", "How many days?", new AbortController().signal, {
      onToken: (text) => tokens.push(text),
      onDone,
      onError: vi.fn(),
    });

    expect(tokens.join("")).toBe("Every employee gets 12 days [1].");
    expect(onDone).toHaveBeenCalledWith(
      expect.objectContaining({
        answered: true,
        citations: [expect.objectContaining({ page_number: 2 })],
      }),
    );
  });

  it("reports a stream error event", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          sseResponse([
            'event: error\ndata: {"detail":"The AI model is unavailable right now."}\n\n',
          ]),
        ),
    );
    const onError = vi.fn();

    await streamMessage("c", "q", new AbortController().signal, {
      onToken: vi.fn(),
      onDone: vi.fn(),
      onError,
    });

    expect(onError).toHaveBeenCalledWith("The AI model is unavailable right now.");
  });
});
