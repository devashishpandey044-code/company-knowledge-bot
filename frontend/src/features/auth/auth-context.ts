import { createContext, useContext } from "react";

import type { Me } from "@/lib/api-types";

export interface SignupInput {
  full_name: string;
  organization_name: string;
  email: string;
  password: string;
}

export interface AcceptInviteInput {
  token: string;
  full_name: string;
  password: string;
}

export interface AuthContextValue {
  status: "loading" | "authenticated" | "anonymous";
  user: Me | null;
  login: (email: string, password: string) => Promise<void>;
  signup: (input: SignupInput) => Promise<void>;
  acceptInvite: (input: AcceptInviteInput) => Promise<void>;
  logout: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}

export function canManage(user: Me | null): boolean {
  return user?.role === "owner" || user?.role === "admin";
}
