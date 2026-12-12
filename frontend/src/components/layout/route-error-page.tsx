import { RefreshCw } from "lucide-react";
import { isRouteErrorResponse, useRouteError } from "react-router";

import { Button } from "@/components/ui/button";

import { Logo } from "./logo";
import { NotFoundPage } from "./not-found-page";

/** Shown instead of a blank screen if a page crashes. Details go to the console, not the user. */
export function RouteErrorPage() {
  const error = useRouteError();
  if (isRouteErrorResponse(error) && error.status === 404) return <NotFoundPage />;
  console.error(error);

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center px-6 text-center">
      <Logo />
      <h1 className="mt-10 text-2xl font-semibold tracking-tight">Something went wrong</h1>
      <p className="mt-2 max-w-sm text-sm text-muted-foreground">
        This page hit an unexpected problem. Reloading usually fixes it. Your data is safe.
      </p>
      <Button className="mt-6" onClick={() => window.location.reload()}>
        <RefreshCw /> Reload page
      </Button>
    </div>
  );
}
