import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type { AssignableRole, CreatedInvite, Member, PendingInvite } from "@/lib/api-types";

export const membersKey = ["members"] as const;
export const invitesKey = ["invites"] as const;

export function useMembers() {
  return useQuery({ queryKey: membersKey, queryFn: () => api<Member[]>("/members") });
}

/** Pending invites. Only owners and admins may see them, so others don't ask. */
export function usePendingInvites(enabled: boolean) {
  return useQuery({
    queryKey: invitesKey,
    queryFn: () => api<PendingInvite[]>("/invites"),
    enabled,
  });
}

export function useCreateInvite() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { email: string; role: AssignableRole }) =>
      api<CreatedInvite>("/invites", { method: "POST", json: input }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: invitesKey }),
  });
}

export function useRevokeInvite() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (inviteId: string) => api<void>(`/invites/${inviteId}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: invitesKey }),
  });
}

export function useChangeRole() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: AssignableRole }) =>
      api<Member>(`/members/${userId}`, { method: "PATCH", json: { role } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: membersKey }),
  });
}

export function useRemoveMember() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => api<void>(`/members/${userId}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: membersKey }),
  });
}

/**
 * The link to send to the invited person. The secret goes after "#", which browsers
 * never send to a server, so it can't end up in server logs or analytics.
 */
export function inviteLink(token: string, origin: string = window.location.origin): string {
  return `${origin}/invite#${token}`;
}

export const ROLE_DESCRIPTIONS: Record<AssignableRole, string> = {
  member: "Can ask questions and browse documents.",
  admin: "Can also upload documents and manage the team.",
};
