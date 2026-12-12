import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { createMemoryRouter, RouterProvider, type RouteObject } from "react-router";
import { vi } from "vitest";

import { AuthContext, type AuthContextValue } from "@/features/auth/auth-context";
import type { Me } from "@/lib/api-types";

export const ownerUser: Me = {
  user_id: "u-owner",
  email: "asha@northwind.example",
  full_name: "Asha Verma",
  org_id: "org-1",
  organization_name: "Northwind Traders",
  role: "owner",
};

export function fakeAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    status: "authenticated",
    user: ownerUser,
    login: vi.fn(),
    signup: vi.fn(),
    acceptInvite: vi.fn(),
    logout: vi.fn(),
    ...overrides,
  };
}

/** Render routes with a fresh query cache, a fake signed-in user, and an in-memory router. */
export function renderWithApp(
  routes: RouteObject[],
  { url, auth = fakeAuth() }: { url: string; auth?: AuthContextValue },
) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const router = createMemoryRouter(routes, { initialEntries: [url] });
  const wrap = (node: ReactNode) => (
    <QueryClientProvider client={queryClient}>
      <AuthContext value={auth}>{node}</AuthContext>
    </QueryClientProvider>
  );
  return { router, ...render(wrap(<RouterProvider router={router} />)) };
}
