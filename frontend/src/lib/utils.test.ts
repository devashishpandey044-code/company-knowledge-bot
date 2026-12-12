import { describe, expect, it } from "vitest";

import { formatBytes, formatRelativeTime, initials } from "./utils";

describe("formatting helpers", () => {
  it("formats file sizes", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(25 * 1024 * 1024)).toBe("25 MB");
  });

  it("formats relative times", () => {
    const now = new Date("2026-12-12T12:00:00Z");
    expect(formatRelativeTime("2026-12-12T11:59:40Z", now)).toBe("just now");
    expect(formatRelativeTime("2026-12-12T11:00:00Z", now)).toBe("1 hour ago");
    expect(formatRelativeTime("2026-12-10T12:00:00Z", now)).toBe("2 days ago");
  });

  it("builds initials for avatars", () => {
    expect(initials("Devashish Pandey")).toBe("DP");
    expect(initials("asha")).toBe("A");
    expect(initials("  ")).toBe("?");
  });
});
