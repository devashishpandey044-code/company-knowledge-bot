import { describe, expect, it } from "vitest";

import { citationNumberFromHref, linkifyCitations } from "./citations";

describe("citations", () => {
  it("turns citation marks into chip links", () => {
    expect(linkifyCitations("12 days [1].")).toBe("12 days [1](#cite-1).");
    expect(linkifyCitations("Both [1, 3]")).toBe("Both [1](#cite-1)[3](#cite-3)");
    expect(linkifyCitations("Two [2][4]")).toBe("Two [2](#cite-2)[4](#cite-4)");
  });

  it("leaves real Markdown links alone", () => {
    expect(linkifyCitations("See [the portal](https://hr.example)")).toBe(
      "See [the portal](https://hr.example)",
    );
  });

  it("reads the number back from a chip link", () => {
    expect(citationNumberFromHref("#cite-12")).toBe(12);
    expect(citationNumberFromHref("https://example.com")).toBeNull();
  });
});
