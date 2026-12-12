import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { toast } from "sonner";

import {
  api,
  refreshAccessToken,
  setAccessToken,
  setSessionExpiredHandler,
} from "@/lib/api-client";
import type { Me, TokenResponse } from "@/lib/api-types";

import {
  AuthContext,
  type AcceptInviteInput,
  type AuthContextValue,
  type SignupInput,
} from "./auth-context";

type State = Pick<AuthContextValue, "status" | "user">;

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<State>({ status: "loading", user: null });

  const startSession = useCallback(async (tokens: TokenResponse) => {
    setAccessToken(tokens.access_token);
    const user = await api<Me>("/auth/me");
    setState({ status: "authenticated", user });
  }, []);

  const endSession = useCallback(() => {
    setAccessToken(null);
    queryClient.clear(); // never show one user's cached data to the next
    setState({ status: "anonymous", user: null });
  }, [queryClient]);

  // On page load: the httpOnly refresh cookie (if any) restores the session
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const token = await refreshAccessToken();
      if (cancelled) return;
      if (!token) {
        setState({ status: "anonymous", user: null });
        return;
      }
      try {
        const user = await api<Me>("/auth/me");
        if (!cancelled) setState({ status: "authenticated", user });
      } catch {
        if (!cancelled) setState({ status: "anonymous", user: null });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      endSession();
      toast.info("Your session has expired. Please sign in again.");
    });
  }, [endSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      ...state,
      login: async (email, password) => {
        const tokens = await api<TokenResponse>("/auth/login", {
          method: "POST",
          json: { email, password },
          anonymous: true,
        });
        await startSession(tokens);
      },
      signup: async (input: SignupInput) => {
        const tokens = await api<TokenResponse>("/auth/signup", {
          method: "POST",
          json: input,
          anonymous: true,
        });
        await startSession(tokens);
      },
      acceptInvite: async (input: AcceptInviteInput) => {
        const tokens = await api<TokenResponse>("/invites/accept", {
          method: "POST",
          json: input,
          anonymous: true,
        });
        queryClient.clear(); // someone else may have been signed in on this browser
        await startSession(tokens);
      },
      logout: async () => {
        try {
          await api("/auth/logout", { method: "POST", anonymous: true });
        } finally {
          endSession();
        }
      },
    }),
    [state, startSession, endSession, queryClient],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}
