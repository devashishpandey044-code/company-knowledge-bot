import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api-client";
import type { Member, PendingInvite } from "@/lib/api-types";
import { fakeAuth, ownerUser, renderWithApp } from "@/test/render";

import { inviteLink } from "./team-api";
import { TeamPage } from "./team-page";

vi.mock("@/lib/api-client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api-client")>()),
  api: vi.fn(),
}));

const members: Member[] = [
  { ...ownerUser, joined_at: "2026-11-01T10:00:00Z" },
  {
    user_id: "u-ravi",
    email: "ravi@northwind.example",
    full_name: "Ravi Kumar",
    role: "member",
    joined_at: "2026-11-20T10:00:00Z",
  },
];

const invites: PendingInvite[] = [
  {
    invite_id: "i-1",
    email: "meera@northwind.example",
    role: "admin",
    created_at: "2026-12-10T10:00:00Z",
    expires_at: "2026-12-17T10:00:00Z",
  },
];

const mockedApi = vi.mocked(api);

beforeEach(() => {
  mockedApi.mockReset();
  mockedApi.mockImplementation(async (path: string) => {
    if (path === "/members") return members;
    if (path === "/invites") return invites;
    throw new Error(`Unexpected request: ${path}`);
  });
});

describe("TeamPage", () => {
  it("lets an owner manage other people but not themselves", async () => {
    renderWithApp([{ path: "/team", element: <TeamPage /> }], { url: "/team" });

    const ravi = (await screen.findByText("Ravi Kumar")).closest("tr");
    expect(ravi).not.toBeNull();
    expect(
      within(ravi as HTMLElement).getByRole("button", { name: "Actions for Ravi Kumar" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Actions for Asha Verma" })).toBeNull();
    expect(screen.getByText("You")).toBeInTheDocument();
    expect(await screen.findByText("meera@northwind.example")).toBeInTheDocument();
  });

  it("hides invites and admin actions from members", async () => {
    const auth = fakeAuth({ user: { ...ownerUser, user_id: "u-ravi", role: "member" } });
    renderWithApp([{ path: "/team", element: <TeamPage /> }], { url: "/team", auth });

    expect(await screen.findByText("Asha Verma")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Invite people/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Actions for/ })).toBeNull();
    expect(screen.queryByText("Pending invites")).toBeNull();
    expect(mockedApi).not.toHaveBeenCalledWith("/invites"); // never asks for what it can't see
  });

  it("creates an invite and shows the link to share", async () => {
    mockedApi.mockImplementation(async (path: string, options?: { method?: string }) => {
      if (path === "/invites" && options?.method === "POST") {
        return {
          invite_id: "i-2",
          email: "new@northwind.example",
          role: "member",
          token: "secret-token-123",
          expires_at: "2026-12-19T10:00:00Z",
        };
      }
      if (path === "/members") return members;
      if (path === "/invites") return [];
      throw new Error(`Unexpected request: ${path}`);
    });
    renderWithApp([{ path: "/team", element: <TeamPage /> }], { url: "/team" });

    await userEvent.click(await screen.findByRole("button", { name: /Invite people/ }));
    await userEvent.type(screen.getByLabelText("Email address"), "new@northwind.example");
    await userEvent.click(screen.getByRole("button", { name: "Create invite link" }));

    expect(await screen.findByLabelText("Invite link")).toHaveValue(inviteLink("secret-token-123"));
    expect(mockedApi).toHaveBeenCalledWith("/invites", {
      method: "POST",
      json: { email: "new@northwind.example", role: "member" },
    });
  });
});

describe("inviteLink", () => {
  it("keeps the secret after #, so it is never sent to a server", () => {
    expect(inviteLink("abc", "https://app.cairn.example")).toBe(
      "https://app.cairn.example/invite#abc",
    );
  });
});
