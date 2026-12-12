import { FileSearch, Lock, Quote } from "lucide-react";
import type { ReactNode } from "react";

import { Logo } from "@/components/layout/logo";

const highlights = [
  { icon: Quote, text: "Every answer cites the exact document and page" },
  { icon: FileSearch, text: "Says “I don’t know” instead of guessing" },
  { icon: Lock, text: "Each company’s data is isolated in the database" },
];

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_minmax(0,560px)]">
      <aside className="relative hidden overflow-hidden bg-[#0b2545] p-12 text-white lg:flex lg:flex-col">
        <div
          aria-hidden
          className="absolute inset-0 bg-[radial-gradient(60rem_40rem_at_10%_-10%,oklch(0.55_0.2_262/.45),transparent),radial-gradient(40rem_30rem_at_110%_110%,oklch(0.45_0.15_250/.4),transparent)]"
        />
        <div
          aria-hidden
          className="absolute inset-0 opacity-[0.07] [background-image:linear-gradient(white_1px,transparent_1px),linear-gradient(90deg,white_1px,transparent_1px)] [background-size:44px_44px]"
        />
        <div className="relative">
          <Logo inverted />
        </div>
        <div className="relative mt-auto max-w-lg">
          <h2 className="text-3xl leading-tight font-semibold tracking-tight text-balance">
            Your company&apos;s knowledge, answered in seconds.
          </h2>
          <p className="mt-3 text-white/70">
            Upload handbooks, policies and docs. Your team asks questions in plain language and gets
            answers they can verify.
          </p>
          <ul className="mt-8 space-y-3">
            {highlights.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-sm text-white/85">
                <span className="grid size-8 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <Icon className="size-4" aria-hidden />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>
      </aside>

      <main className="flex flex-col px-6 py-10 sm:px-12">
        <div className="lg:hidden">
          <Logo />
        </div>
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-10">
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1.5 text-sm text-muted-foreground">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <div className="mt-6 text-sm text-muted-foreground">{footer}</div>
        </div>
      </main>
    </div>
  );
}
