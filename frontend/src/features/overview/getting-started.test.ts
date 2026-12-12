import { describe, expect, it } from "vitest";

import { gettingStartedSteps, greeting } from "./getting-started";

describe("gettingStartedSteps", () => {
  it("gives admins three steps, ticking off what already exists", () => {
    const steps = gettingStartedSteps({
      documentCount: 2,
      conversationCount: 0,
      memberCount: 1,
      canManage: true,
    });

    expect(steps.map((step) => [step.id, step.done])).toEqual([
      ["upload", true],
      ["ask", false],
      ["invite", false],
    ]);
  });

  it("doesn't ask members to do things only admins can do", () => {
    const steps = gettingStartedSteps({
      documentCount: 0,
      conversationCount: 0,
      memberCount: 5,
      canManage: false,
    });

    expect(steps.map((step) => step.id)).toEqual(["upload", "ask"]);
    expect(steps[0]?.href).toBeUndefined(); // members can't upload, so no button
  });
});

describe("greeting", () => {
  it("follows the time of day", () => {
    expect(greeting(new Date(2026, 0, 1, 9))).toBe("Good morning");
    expect(greeting(new Date(2026, 0, 1, 14))).toBe("Good afternoon");
    expect(greeting(new Date(2026, 0, 1, 21))).toBe("Good evening");
  });
});
