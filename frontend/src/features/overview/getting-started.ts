export interface SetupStep {
  id: "upload" | "ask" | "invite";
  title: string;
  description: string;
  done: boolean;
  /** Where the step's button goes. Absent when the user can't do it themselves. */
  href?: string;
  action?: string;
}

interface Progress {
  documentCount: number;
  conversationCount: number;
  memberCount: number;
  canManage: boolean;
}

/** The "getting started" checklist, worked out from what already exists in the workspace. */
export function gettingStartedSteps({
  documentCount,
  conversationCount,
  memberCount,
  canManage,
}: Progress): SetupStep[] {
  const steps: SetupStep[] = [
    canManage
      ? {
          id: "upload",
          title: "Upload your first document",
          description: "A handbook, policy or FAQ. PDF, Word, text and Markdown all work.",
          done: documentCount > 0,
          href: "/documents",
          action: "Upload",
        }
      : {
          id: "upload",
          title: "Wait for documents",
          description: "An admin uploads your company's documents. Ask them if this takes a while.",
          done: documentCount > 0,
        },
    {
      id: "ask",
      title: "Ask your first question",
      description: "Every answer links to the document and page it came from.",
      done: conversationCount > 0,
      href: "/chat",
      action: "Ask",
    },
  ];
  if (canManage) {
    steps.push({
      id: "invite",
      title: "Invite a teammate",
      description: "Share a secure link. You choose whether they join as a member or an admin.",
      done: memberCount > 1,
      href: "/team",
      action: "Invite",
    });
  }
  return steps;
}

export function greeting(now: Date = new Date()): string {
  const hour = now.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}
