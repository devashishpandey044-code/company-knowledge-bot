import { FileText, Lock, Quote, SearchCheck } from "lucide-react";
import { Link } from "react-router";

import { LogoMark } from "@/components/layout/logo";
import { canManage, useAuth } from "@/features/auth/auth-context";
import { useDocuments } from "@/features/documents/documents-api";

const promises = [
  {
    icon: Quote,
    title: "Cited answers",
    text: "Every fact links to the document and page it came from.",
  },
  {
    icon: SearchCheck,
    title: "Honest when unsure",
    text: "If your documents don't say, Cairn tells you.",
  },
  {
    icon: Lock,
    title: "Private to you",
    text: "Only you can see your chats, even within your company.",
  },
];

/** The start of a new chat: what Cairn can answer from, and what to expect. */
export function EmptyChat() {
  const { user } = useAuth();
  const { data: documents } = useDocuments();
  const ready = documents?.filter((document) => document.status === "ready").length;

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col items-center px-4 pt-[12vh] text-center">
      <span className="grid size-14 place-items-center rounded-2xl border bg-surface shadow-xs">
        <LogoMark className="size-8" />
      </span>
      <h1 className="mt-5 text-2xl font-semibold tracking-tight">What would you like to know?</h1>
      {ready === undefined ? (
        <p className="mt-2 h-5 text-sm text-muted-foreground" />
      ) : ready > 0 ? (
        <p className="mt-2 text-sm text-muted-foreground">
          Cairn answers from{" "}
          <Link to="/documents" className="font-medium text-foreground hover:underline">
            {ready} {ready === 1 ? "document" : "documents"}
          </Link>{" "}
          in {user?.organization_name}.
        </p>
      ) : (
        <div className="mt-4 flex items-center gap-2 rounded-lg border bg-surface px-4 py-2.5 text-sm">
          <FileText className="size-4 text-muted-foreground" aria-hidden />
          {canManage(user) ? (
            <span>
              No documents yet.{" "}
              <Link to="/documents" className="font-medium text-primary hover:underline">
                Upload some
              </Link>{" "}
              so Cairn has something to answer from.
            </span>
          ) : (
            <span>No documents yet. Ask an admin to upload your company&apos;s documents.</span>
          )}
        </div>
      )}
      <ul className="mt-10 grid w-full gap-3 text-left sm:grid-cols-3">
        {promises.map(({ icon: Icon, title, text }) => (
          <li key={title} className="rounded-xl border bg-surface p-4">
            <Icon className="size-4 text-primary" aria-hidden />
            <p className="mt-2.5 text-sm font-medium">{title}</p>
            <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">{text}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
