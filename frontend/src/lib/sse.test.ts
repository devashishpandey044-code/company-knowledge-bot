import { describe, expect, it } from "vitest";

import { createSseParser } from "./sse";

describe("SSE parser", () => {
  it("reads complete events", () => {
    const parser = createSseParser();

    const events = parser.push('event: token\ndata: {"text":"Hi"}\n\nevent: done\ndata: {}\n\n');

    expect(events).toEqual([
      { event: "token", data: '{"text":"Hi"}' },
      { event: "done", data: "{}" },
    ]);
  });

  it("waits for the rest of an event that was cut between network chunks", () => {
    const parser = createSseParser();

    expect(parser.push('event: token\ndata: {"te')).toEqual([]);
    expect(parser.push('xt":"Hello"}\n')).toEqual([]);
    expect(parser.push("\n")).toEqual([{ event: "token", data: '{"text":"Hello"}' }]);
  });

  it("handles Windows line endings and ignores comments", () => {
    const parser = createSseParser();

    expect(parser.push(": keep-alive\r\n\r\nevent: error\r\ndata: oops\r\n\r\n")).toEqual([
      { event: "error", data: "oops" },
    ]);
  });
});
