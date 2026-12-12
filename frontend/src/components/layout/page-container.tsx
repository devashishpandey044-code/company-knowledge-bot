import type { ReactNode } from "react";

/** The standard page width and padding (full-screen pages like chat don't use it). */
export function PageContainer({ children }: { children: ReactNode }) {
  return <div className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-8">{children}</div>;
}
