import { render, screen } from "@testing-library/react";
import { createMemoryRouter, Link, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";

import { Button } from "./button";

describe("Button", () => {
  it("can style a link instead of rendering a button", () => {
    const router = createMemoryRouter([
      {
        path: "/",
        element: (
          <Button asChild>
            <Link to="/chat">Ask a question</Link>
          </Button>
        ),
      },
    ]);
    render(<RouterProvider router={router} />);

    const link = screen.getByRole("link", { name: "Ask a question" });
    expect(link).toHaveAttribute("href", "/chat");
    expect(link.className).toContain("bg-primary");
  });

  it("shows a spinner and blocks clicks while loading", () => {
    render(<Button loading>Save</Button>);

    const button = screen.getByRole("button", { name: "Save" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
  });
});
