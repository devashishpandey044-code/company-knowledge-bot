import {
  Clock,
  MoreHorizontal,
  RefreshCw,
  Shield,
  User,
  UserMinus,
  UserPlus,
  X,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { canManage as canManageTeam, useAuth } from "@/features/auth/auth-context";
import { ApiError } from "@/lib/api-client";
import type { Member, PendingInvite } from "@/lib/api-types";
import { formatRelativeTime, initials } from "@/lib/utils";

import { InviteDialog } from "./invite-dialog";
import { RoleBadge } from "./role-badge";
import {
  useChangeRole,
  useMembers,
  usePendingInvites,
  useRemoveMember,
  useRevokeInvite,
} from "./team-api";

const joinedFormat = new Intl.DateTimeFormat("en", {
  day: "numeric",
  month: "short",
  year: "numeric",
});

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong.";
}

export function TeamPage() {
  const { user } = useAuth();
  const canManage = canManageTeam(user);
  const members = useMembers();
  const invites = usePendingInvites(canManage);
  const [inviteOpen, setInviteOpen] = useState(false);

  return (
    <PageContainer>
      <div className="space-y-8">
        <PageHeader
          title="Team"
          description={`People in ${user?.organization_name ?? "your workspace"} and what they can do.`}
          actions={
            canManage && (
              <Button onClick={() => setInviteOpen(true)}>
                <UserPlus /> Invite people
              </Button>
            )
          }
        />

        <section aria-labelledby="members-heading" className="space-y-3">
          <div className="flex items-baseline justify-between">
            <h2 id="members-heading" className="text-sm font-semibold">
              Members
              {members.data && (
                <span className="ml-2 font-normal text-muted-foreground tabular-nums">
                  {members.data.length}
                </span>
              )}
            </h2>
          </div>
          {members.isPending && <ListSkeleton rows={3} />}
          {members.isError && (
            <LoadError onRetry={() => void members.refetch()} loading={members.isRefetching} />
          )}
          {members.data && (
            <MembersTable
              members={members.data}
              currentUserId={user?.user_id}
              canManage={canManage}
            />
          )}
        </section>

        {canManage && (
          <section aria-labelledby="invites-heading" className="space-y-3">
            <h2 id="invites-heading" className="text-sm font-semibold">
              Pending invites
              {invites.data && invites.data.length > 0 && (
                <span className="ml-2 font-normal text-muted-foreground tabular-nums">
                  {invites.data.length}
                </span>
              )}
            </h2>
            {invites.isPending && <ListSkeleton rows={1} />}
            {invites.isError && (
              <LoadError onRetry={() => void invites.refetch()} loading={invites.isRefetching} />
            )}
            {invites.data && invites.data.length === 0 && (
              <div className="rounded-xl border border-dashed px-6 py-8 text-center">
                <p className="text-sm text-muted-foreground">
                  No pending invites. Invited people appear here until they join.
                </p>
              </div>
            )}
            {invites.data && invites.data.length > 0 && <InvitesTable invites={invites.data} />}
          </section>
        )}

        {!canManage && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Shield className="size-4" aria-hidden />
            Only owners and admins can invite people or change roles.
          </p>
        )}
      </div>

      <InviteDialog open={inviteOpen} onOpenChange={setInviteOpen} />
    </PageContainer>
  );
}

function MembersTable({
  members,
  currentUserId,
  canManage,
}: {
  members: Member[];
  currentUserId: string | undefined;
  canManage: boolean;
}) {
  const changeRole = useChangeRole();
  const removeMember = useRemoveMember();
  const [toRemove, setToRemove] = useState<Member | null>(null);

  const setRole = (member: Member, role: "admin" | "member") =>
    changeRole.mutate(
      { userId: member.user_id, role },
      {
        onSuccess: () =>
          toast.success(`${member.full_name} is now ${role === "admin" ? "an admin" : "a member"}`),
        onError: (error) => toast.error(errorText(error)),
      },
    );

  const confirmRemove = () => {
    if (!toRemove) return;
    removeMember.mutate(toRemove.user_id, {
      onSuccess: () => {
        toast.success(`Removed ${toRemove.full_name}`);
        setToRemove(null);
      },
      onError: (error) => toast.error(errorText(error)),
    });
  };

  return (
    <>
      <div className="overflow-hidden rounded-xl border bg-surface shadow-xs">
        <table className="w-full text-sm">
          <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-medium">
                Name
              </th>
              <th scope="col" className="hidden px-4 py-2.5 font-medium sm:table-cell">
                Role
              </th>
              <th
                scope="col"
                className="hidden px-4 py-2.5 font-medium whitespace-nowrap sm:table-cell"
              >
                Joined
              </th>
              <th scope="col" className="px-2 py-2.5">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {members.map((member) => {
              const isYou = member.user_id === currentUserId;
              const editable = canManage && !isYou && member.role !== "owner";
              return (
                <tr key={member.user_id} className="hover:bg-muted/30">
                  {/* max-w-0 + w-full lets long names and emails shorten with "…" on phones */}
                  <td className="w-full max-w-0 px-4 py-3">
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="grid size-8 shrink-0 place-items-center rounded-full bg-accent text-xs font-semibold text-accent-foreground">
                        {initials(member.full_name)}
                      </span>
                      <div className="min-w-0">
                        <p className="flex items-center gap-2 truncate font-medium">
                          {member.full_name}
                          {isYou && <Badge className="py-0 text-[11px]">You</Badge>}
                        </p>
                        <p className="truncate text-xs text-muted-foreground">{member.email}</p>
                        <div className="mt-1.5 sm:hidden">
                          <RoleBadge role={member.role} />
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="hidden px-4 py-3 sm:table-cell">
                    <RoleBadge role={member.role} />
                  </td>
                  <td className="hidden px-4 py-3 whitespace-nowrap text-muted-foreground sm:table-cell">
                    {joinedFormat.format(new Date(member.joined_at))}
                  </td>
                  <td className="px-2 py-3 text-right">
                    {editable && (
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${member.full_name}`}
                          >
                            <MoreHorizontal />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          {member.role === "member" ? (
                            <DropdownMenuItem onSelect={() => setRole(member, "admin")}>
                              <Shield /> Make admin
                            </DropdownMenuItem>
                          ) : (
                            <DropdownMenuItem onSelect={() => setRole(member, "member")}>
                              <User /> Make member
                            </DropdownMenuItem>
                          )}
                          <DropdownMenuSeparator />
                          <DropdownMenuItem destructive onSelect={() => setToRemove(member)}>
                            <UserMinus /> Remove from workspace
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <ConfirmDialog
        open={toRemove !== null}
        onOpenChange={(open) => !open && setToRemove(null)}
        title={`Remove ${toRemove?.full_name ?? "member"}?`}
        description="They'll lose access right away and be signed out on every device. Documents they uploaded stay in the workspace."
        confirmLabel="Remove"
        onConfirm={confirmRemove}
        loading={removeMember.isPending}
      />
    </>
  );
}

function InvitesTable({ invites }: { invites: PendingInvite[] }) {
  const revoke = useRevokeInvite();
  const [toRevoke, setToRevoke] = useState<PendingInvite | null>(null);

  const confirmRevoke = () => {
    if (!toRevoke) return;
    revoke.mutate(toRevoke.invite_id, {
      onSuccess: () => {
        toast.success(`Revoked the invite for ${toRevoke.email}`);
        setToRevoke(null);
      },
      onError: (error) => toast.error(errorText(error)),
    });
  };

  return (
    <>
      <ul className="divide-y overflow-hidden rounded-xl border bg-surface shadow-xs">
        {invites.map((invite) => (
          <li key={invite.invite_id} className="flex items-center gap-3 px-4 py-3 text-sm">
            <span className="grid size-8 shrink-0 place-items-center rounded-full border border-dashed text-muted-foreground">
              <Clock className="size-3.5" aria-hidden />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium">{invite.email}</p>
              <p className="text-xs text-muted-foreground">
                <span className="capitalize sm:hidden">{invite.role} · </span>
                Invited {formatRelativeTime(invite.created_at)} · expires{" "}
                {formatRelativeTime(invite.expires_at)}
              </p>
            </div>
            <span className="hidden sm:block">
              <RoleBadge role={invite.role} />
            </span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setToRevoke(invite)}
              aria-label={`Revoke invite for ${invite.email}`}
            >
              <X /> <span className="hidden sm:inline">Revoke</span>
            </Button>
          </li>
        ))}
      </ul>

      <ConfirmDialog
        open={toRevoke !== null}
        onOpenChange={(open) => !open && setToRevoke(null)}
        title="Revoke this invite?"
        description={`The link sent to ${toRevoke?.email ?? "this person"} will stop working immediately.`}
        confirmLabel="Revoke invite"
        onConfirm={confirmRevoke}
        loading={revoke.isPending}
      />
    </>
  );
}

function ListSkeleton({ rows }: { rows: number }) {
  return (
    <div className="divide-y rounded-xl border bg-surface">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="flex items-center gap-3 px-4 py-3">
          <Skeleton className="size-8 rounded-full" />
          <div className="flex-1 space-y-1.5">
            <Skeleton className="h-3.5 w-40" />
            <Skeleton className="h-3 w-56" />
          </div>
        </div>
      ))}
    </div>
  );
}

function LoadError({ onRetry, loading }: { onRetry: () => void; loading: boolean }) {
  return (
    <div className="flex items-center justify-between rounded-xl border bg-surface px-4 py-3 text-sm">
      <span className="text-muted-foreground">Couldn&apos;t load this list.</span>
      <Button variant="secondary" size="sm" onClick={onRetry} loading={loading}>
        <RefreshCw /> Try again
      </Button>
    </div>
  );
}
