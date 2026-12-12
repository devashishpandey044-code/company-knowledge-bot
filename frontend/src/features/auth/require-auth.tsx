import { Navigate, Outlet, useLocation } from "react-router";

import { FullPageSpinner } from "@/components/layout/full-page-spinner";

import { useAuth } from "./auth-context";

/** Pages inside here need a signed-in user; others are sent to the sign-in page. */
export function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <FullPageSpinner />;
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}

/** Sign-in and sign-up pages: already signed-in users go straight to the app. */
export function RedirectIfAuthenticated() {
  const { status } = useAuth();
  if (status === "loading") return <FullPageSpinner />;
  if (status === "authenticated") return <Navigate to="/" replace />;
  return <Outlet />;
}
