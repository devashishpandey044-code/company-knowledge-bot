import {
  ArrowRight,
  CheckCircle2,
  FileText,
  MessageSquare,
  MessageSquarePlus,
  Sparkles,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { canManage as canManageWorkspace, useAuth } from "@/features/auth/auth-context";
import { useConversations } from "@/features/chat/chat-api";
import { useDocuments } from "@/features/documents/documents-api";
import { StatusBadge } from "@/features/documents/status-badge";
import { useMembers, usePendingInvites } from "@/features/team/team-api";
import { formatRelativeTime, cn } from "@/lib/utils";
import { formatResetTime, useUsage } from "@/lib/use-usage";

import { gettingStartedSteps, greeting, type SetupStep } from "./getting-started";

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

/** The home page: today's usage, the state of the knowledge base, and what to do next. */
export function OverviewPage() {
  const { user } = useAuth();
  const canManage = canManageWorkspace(user);
  const usage = useUsage();
  const documents = useDocuments();
  const conversations = useConversations();
  const members = useMembers();
  const invites = usePendingInvites(canManage);

  const docs = documents.data ?? [];
  const ready = docs.filter((document) => document.status === "ready").length;
  const inProgress = docs.filter(
    (document) => document.status === "queued" || document.status === "processing",
  ).length;
  const failed = docs.filter((document) => document.status === "failed").length;

  const loaded = documents.data && conversations.data && members.data;
  const steps = loaded
    ? gettingStartedSteps({
        documentCount: docs.length,
        conversationCount: conversations.data.length,
        memberCount: members.data.length,
        canManage,
      })
    : [];
  const showSetup = steps.some((step) => !step.done);
  const firstName = user?.full_name.split(" ")[0] ?? "";

  return (
    <PageContainer>
      <div className="space-y-8">
        <PageHeader
          title={`${greeting()}, ${firstName}`}
          description={`Here's how ${user?.organization_name ?? "your workspace"} is using Cairn today.`}
          actions={
            <Button asChild>
              <Link to="/chat">
                <MessageSquarePlus /> Ask a question
              </Link>
            </Button>
          }
        />

        <section aria-label="Key numbers" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            icon={Sparkles}
            label="AI questions today"
            loading={!usage.data}
            value={
              usage.data && (
                <>
                  {usage.data.questions_used}
                  <span className="text-base font-normal text-muted-foreground">
                    {" "}
                    / {usage.data.daily_limit}
                  </span>
                </>
              )
            }
            footer={
              usage.data && (
                <div className="space-y-2">
                  <Progress
                    value={
                      usage.data.daily_limit
                        ? (usage.data.questions_used / usage.data.daily_limit) * 100
                        : 0
                    }
                  />
                  <span>
                    Company-wide · resets in {formatResetTime(usage.data.resets_in_seconds)}
                  </span>
                </div>
              )
            }
          />
          <StatCard
            icon={FileText}
            label="Documents ready"
            href="/documents"
            loading={!documents.data}
            value={ready}
            footer={
              docs.length === 0
                ? "Nothing uploaded yet"
                : [inProgress > 0 && `${inProgress} processing`, failed > 0 && `${failed} failed`]
                    .filter(Boolean)
                    .join(" · ") || `All ${plural(docs.length, "document")} searchable`
            }
            footerTone={failed > 0 ? "danger" : undefined}
          />
          <StatCard
            icon={Users}
            label="Team members"
            href="/team"
            loading={!members.data}
            value={members.data?.length}
            footer={
              canManage && invites.data
                ? invites.data.length > 0
                  ? `${plural(invites.data.length, "pending invite")}`
                  : "No pending invites"
                : `In ${user?.organization_name ?? "your workspace"}`
            }
          />
          <StatCard
            icon={MessageSquare}
            label="Your conversations"
            href="/chat"
            loading={!conversations.data}
            value={conversations.data?.length}
            footer={
              conversations.data?.[0]
                ? `Last active ${formatRelativeTime(conversations.data[0].updated_at)}`
                : "Private to you"
            }
          />
        </section>

        {showSetup && <GettingStarted steps={steps} />}

        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Recent conversations" href="/chat" linkLabel="Open chat">
            {!conversations.data ? (
              <RowsSkeleton />
            ) : conversations.data.length === 0 ? (
              <EmptyRow text="No conversations yet. Ask your first question to get started." />
            ) : (
              conversations.data.slice(0, 5).map((conversation) => (
                <Link
                  key={conversation.id}
                  to={`/chat/${conversation.id}`}
                  className="flex items-center gap-3 px-4 py-3 text-sm hover:bg-muted/40"
                >
                  <MessageSquare className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span className="min-w-0 flex-1 truncate font-medium">
                    {conversation.title || "Untitled conversation"}
                  </span>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {formatRelativeTime(conversation.updated_at)}
                  </span>
                </Link>
              ))
            )}
          </Panel>

          <Panel title="Recently added documents" href="/documents" linkLabel="All documents">
            {!documents.data ? (
              <RowsSkeleton />
            ) : docs.length === 0 ? (
              <EmptyRow
                text={
                  canManage
                    ? "Upload handbooks, policies and FAQs so Cairn has something to answer from."
                    : "No documents yet. An admin will upload them."
                }
              />
            ) : (
              docs.slice(0, 5).map((document) => (
                <div key={document.id} className="flex items-center gap-3 px-4 py-3 text-sm">
                  <FileText className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span className="min-w-0 flex-1 truncate font-medium">{document.filename}</span>
                  <StatusBadge document={document} />
                </div>
              ))
            )}
          </Panel>
        </div>
      </div>
    </PageContainer>
  );
}

function StatCard({
  icon: Icon,
  label,
  value,
  footer,
  footerTone,
  href,
  loading,
}: {
  icon: LucideIcon;
  label: string;
  value: ReactNode;
  footer: ReactNode;
  footerTone?: "danger";
  href?: string;
  loading: boolean;
}) {
  const body = (
    <Card
      className={cn(
        "flex h-full flex-col gap-3 p-5",
        href && "transition-colors group-hover:border-ring/40",
      )}
    >
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span className="font-medium">{label}</span>
        <Icon className="size-4" aria-hidden />
      </div>
      {loading ? (
        <>
          <Skeleton className="h-8 w-16" />
          <Skeleton className="h-3 w-32" />
        </>
      ) : (
        <>
          <p className="text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
          <div
            className={cn(
              "mt-auto text-xs text-muted-foreground",
              footerTone === "danger" && "text-destructive",
            )}
          >
            {footer}
          </div>
        </>
      )}
    </Card>
  );
  return href ? (
    <Link
      to={href}
      className="group rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      {body}
    </Link>
  ) : (
    body
  );
}

function GettingStarted({ steps }: { steps: SetupStep[] }) {
  const done = steps.filter((step) => step.done).length;
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-col gap-3 border-b px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold">Get your workspace ready</h2>
          <p className="mt-0.5 text-sm text-muted-foreground">
            {done} of {steps.length} done. This disappears once everything is set up.
          </p>
        </div>
        <Progress value={(done / steps.length) * 100} className="sm:w-48" />
      </div>
      <ol className="divide-y">
        {steps.map((step, index) => (
          <li key={step.id} className="flex items-center gap-4 px-5 py-4">
            {step.done ? (
              <CheckCircle2 className="size-6 shrink-0 text-success" aria-label="Done" />
            ) : (
              <span className="grid size-6 shrink-0 place-items-center rounded-full border text-xs font-medium text-muted-foreground">
                {index + 1}
              </span>
            )}
            <div className="min-w-0 flex-1">
              <p
                className={cn(
                  "text-sm font-medium",
                  step.done && "text-muted-foreground line-through decoration-muted-foreground/40",
                )}
              >
                {step.title}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">{step.description}</p>
            </div>
            {!step.done && step.href && (
              <Button asChild variant="secondary" size="sm">
                <Link to={step.href}>
                  {step.action} <ArrowRight />
                </Link>
              </Button>
            )}
          </li>
        ))}
      </ol>
    </Card>
  );
}

function Panel({
  title,
  href,
  linkLabel,
  children,
}: {
  title: string;
  href: string;
  linkLabel: string;
  children: ReactNode;
}) {
  return (
    <Card className="overflow-hidden">
      <div className="flex items-center justify-between border-b px-4 py-3">
        <h2 className="text-sm font-semibold">{title}</h2>
        <Link
          to={href}
          className="flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground"
        >
          {linkLabel} <ArrowRight className="size-3" aria-hidden />
        </Link>
      </div>
      <div className="divide-y">{children}</div>
    </Card>
  );
}

function RowsSkeleton() {
  return (
    <>
      {[0, 1, 2].map((row) => (
        <div key={row} className="flex items-center gap-3 px-4 py-3">
          <Skeleton className="size-4" />
          <Skeleton className="h-3.5 flex-1" />
        </div>
      ))}
    </>
  );
}

function EmptyRow({ text }: { text: string }) {
  return <p className="px-4 py-8 text-center text-sm text-muted-foreground">{text}</p>;
}
