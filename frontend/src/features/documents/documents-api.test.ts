import { describe, expect, it } from "vitest";

import { validateFile } from "./documents-api";

function file(name: string, size: number): File {
  return new File([new Uint8Array(size)], name);
}

describe("validateFile", () => {
  it("accepts supported documents", () => {
    expect(validateFile(file("handbook.PDF", 1000))).toBeNull();
    expect(validateFile(file("notes.md", 10))).toBeNull();
  });

  it("rejects other types, empty files and files over the limit", () => {
    expect(validateFile(file("photo.png", 1000))).toMatch(/Unsupported file type/);
    expect(validateFile(file("empty.txt", 0))).toBe("The file is empty.");
    expect(validateFile(file("huge.pdf", 26 * 1024 * 1024))).toBe("Larger than 25 MB.");
  });
});
