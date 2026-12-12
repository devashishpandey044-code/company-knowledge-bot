import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api-client";

import { AuthContext, type AuthContextValue } from "./auth-context";
import { LoginPage } from "./login-page";

function renderLogin(login: AuthContextValue["login"]) {
  const auth: AuthContextValue = {
    status: "anonymous",
    user: null,
    login,
    signup: vi.fn(),
    acceptInvite: vi.fn(),
    logout: vi.fn(),
  };
  const router = createMemoryRouter(
    [
      { path: "/login", element: <LoginPage /> },
      { path: "/", element: <p>Signed in home</p> },
    ],
    { initialEntries: ["/login"] },
  );
  render(
    <AuthContext value={auth}>
      <RouterProvider router={router} />
    </AuthContext>,
  );
}

describe("LoginPage", () => {
  it("shows field errors without calling the server", async () => {
    const login = vi.fn();
    renderLogin(login);

    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Enter a valid email address")).toBeInTheDocument();
    expect(screen.getByText("Enter your password")).toBeInTheDocument();
    expect(login).not.toHaveBeenCalled();
  });

  it("signs in and goes to the app", async () => {
    const login = vi.fn().mockResolvedValue(undefined);
    renderLogin(login);

    await userEvent.type(screen.getByLabelText("Work email"), "asha@acme.com");
    await userEvent.type(screen.getByLabelText("Password"), "correct-horse");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(login).toHaveBeenCalledWith("asha@acme.com", "correct-horse");
    expect(await screen.findByText("Signed in home")).toBeInTheDocument();
  });

  it("explains a lockout in minutes", async () => {
    const login = vi.fn().mockRejectedValue(new ApiError(429, "Too many attempts", 900));
    renderLogin(login);

    await userEvent.type(screen.getByLabelText("Work email"), "asha@acme.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Too many attempts. Try again in 15 minutes.",
    );
  });
});
