import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Citation } from "@/lib/api-types";

import { AssistantMessage } from "./messages";

const citation: Citation = {
  number: 1,
  chunk_id: "c1",
  document_id: "d1",
  filename: "leave_policy.pdf",
  page_number: 2,
  snippet: "Every full-time employee receives 12 days of casual leave per calendar year.",
};

describe("AssistantMessage", () => {
  it("shows a clickable source chip that reveals the exact passage", async () => {
    render(
      <AssistantMessage
        content="Every employee gets **12 days** of casual leave [1]."
        citations={[citation]}
        answered
      />,
    );

    expect(screen.getByText("12 days")).toContainHTML("strong"); // Markdown is rendered
    await userEvent.click(
      screen.getByRole("button", { name: /Source 1: leave_policy.pdf, page 2/ }),
    );

    expect(await screen.findByRole("dialog")).toHaveTextContent("12 days of casual leave");
  });

  it("explains honestly when the documents don't contain the answer", () => {
    render(
      <AssistantMessage
        content="I don't know based on the available documents."
        citations={[]}
        answered={false}
      />,
    );

    expect(screen.getByText("Not found in your documents")).toBeInTheDocument();
    expect(screen.queryByText("Sources")).not.toBeInTheDocument();
  });
});
