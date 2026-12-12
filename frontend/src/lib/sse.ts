/**
 * A small parser for Server-Sent Events (SSE), the text format the chat stream uses:
 *
 *   event: token
 *   data: {"text": "Hello"}
 *   (blank line)
 *
 * Network chunks can end in the middle of an event, so the parser keeps the unfinished
 * part in a buffer until the rest arrives.
 */

export interface SseEvent {
  event: string;
  data: string;
}

function parseBlock(block: string): SseEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (!line || line.startsWith(":")) continue; // empty line or comment
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "event") event = value;
    else if (field === "data") data.push(value);
  }
  return data.length > 0 ? { event, data: data.join("\n") } : null;
}

export function createSseParser() {
  let buffer = "";
  return {
    /** Add a chunk of text; returns every event that is now complete. */
    push(chunk: string): SseEvent[] {
      buffer += chunk.replace(/\r\n/g, "\n");
      const events: SseEvent[] = [];
      let end = buffer.indexOf("\n\n");
      while (end !== -1) {
        const event = parseBlock(buffer.slice(0, end));
        if (event) events.push(event);
        buffer = buffer.slice(end + 2);
        end = buffer.indexOf("\n\n");
      }
      return events;
    },
  };
}
