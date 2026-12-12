import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, Navigate, RouterProvider } from "react-router";
import { Toaster } from "sonner";

import { AppShell } from "@/components/layout/app-shell";
import { NotFoundPage } from "@/components/layout/not-found-page";
import { RouteErrorPage } from "@/components/layout/route-error-page";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthProvider } from "@/features/auth/auth-provider";
import { AcceptInvitePage } from "@/features/auth/accept-invite-page";
import { LoginPage } from "@/features/auth/login-page";
import { RedirectIfAuthenticated, RequireAuth } from "@/features/auth/require-auth";
import { SignupPage } from "@/features/auth/signup-page";
import { ChatPage } from "@/features/chat/chat-page";
import { DocumentsPage } from "@/features/documents/documents-page";
import { OverviewPage } from "@/features/overview/overview-page";
import { TeamPage } from "@/features/team/team-page";
import { ApiError } from "@/lib/api-client";
import { useTheme } from "@/lib/theme";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Don't retry errors that won't fix themselves (bad request, forbidden, not found...)
      retry: (failureCount, error) =>
        !(error instanceof ApiError && error.status >= 400 && error.status < 500) &&
        failureCount < 2,
      refetchOnWindowFocus: false,
    },
  },
});

const router = createBrowserRouter([
  {
    // One error screen for every page, instead of React Router's developer message
    errorElement: <RouteErrorPage />,
    children: [
      {
        element: <RedirectIfAuthenticated />,
        children: [
          { path: "/login", element: <LoginPage /> },
          { path: "/signup", element: <SignupPage /> },
        ],
      },
      // Invite links work whether or not someone is signed in on this browser
      { path: "/invite", element: <AcceptInvitePage /> },
      {
        element: <RequireAuth />,
        children: [
          {
            element: <AppShell />,
            children: [
              { index: true, element: <Navigate to="/overview" replace /> },
              { path: "/overview", element: <OverviewPage /> },
              // One route for "/chat" and "/chat/:id", so starting a chat doesn't reload the page
              { path: "/chat/:conversationId?", element: <ChatPage /> },
              { path: "/documents", element: <DocumentsPage /> },
              { path: "/team", element: <TeamPage /> },
            ],
          },
        ],
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);

function ThemedToaster() {
  const [theme] = useTheme();
  return <Toaster theme={theme} position="bottom-right" richColors closeButton />;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <TooltipProvider>
          <RouterProvider router={router} />
          <ThemedToaster />
        </TooltipProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
