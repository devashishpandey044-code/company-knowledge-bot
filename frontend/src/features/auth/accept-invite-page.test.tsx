import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, api } from "@/lib/api-client";
import { fakeAuth, renderWithApp } from "@/test/render";

import { AcceptInvitePage } from "./accept-invite-page";

vi.mock("@/lib/api-client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api-client")>()),
  api: vi.fn(),
}));

const mockedApi = vi.mocked(api);
const TOKEN = "invite-token-0123456789";

const routes = [
  { path: "/invite", element: <AcceptInvitePage /> },
  { path: "/", element: <p>Workspace home</p> },
];

// Braces matter: a function returned from beforeEach would run as a cleanup step
beforeEach(() => {
  mockedApi.mockReset();
});

describe("AcceptInvitePage", () => {
  it("shows who invited you, then joins and opens the app", async () => {
    mockedApi.mockResolvedValue({
      organization_name: "Northwind Traders",
      email: "meera@northwind.example",
      role: "admin",
      expires_at: "2026-12-17T10:00:00Z",
    });
    const acceptInvite = vi.fn().mockResolvedValue(undefined);
    renderWithApp(routes, {
      url: `/invite#${TOKEN}`,
      auth: fakeAuth({ status: "anonymous", user: null, acceptInvite }),
    });

    expect(
      await screen.findByRole("heading", { name: "Join Northwind Traders" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Work email")).toHaveValue("meera@northwind.example");

    await userEvent.type(screen.getByLabelText("Your name"), "Meera Shah");
    await userEvent.type(screen.getByLabelText("Choose a password"), "a-long-password");
    await userEvent.click(screen.getByRole("button", { name: "Join workspace" }));

    expect(acceptInvite).toHaveBeenCalledWith({
      token: TOKEN,
      full_name: "Meera Shah",
      password: "a-long-password",
    });
    expect(await screen.findByText("Workspace home")).toBeInTheDocument();
  });

  it("explains an expired or revoked link", async () => {
    mockedApi.mockImplementation(async () => {
      throw new ApiError(400, "Invite is invalid or expired");
    });
    renderWithApp(routes, { url: `/invite#${TOKEN}`, auth: fakeAuth({ status: "anonymous" }) });

    expect(
      await screen.findByRole("heading", { name: "This invite link doesn't work" }),
    ).toBeInTheDocument();
  });

  it("doesn't call the server when the link has no token", async () => {
    renderWithApp(routes, { url: "/invite", auth: fakeAuth({ status: "anonymous" }) });

    expect(
      await screen.findByRole("heading", { name: "This invite link doesn't work" }),
    ).toBeInTheDocument();
    expect(mockedApi).not.toHaveBeenCalled();
  });
});
