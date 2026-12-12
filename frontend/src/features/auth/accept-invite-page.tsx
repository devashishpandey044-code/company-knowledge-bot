import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { LinkIcon } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api } from "@/lib/api-client";
import type { InvitePreview } from "@/lib/api-types";

import { useAuth } from "./auth-context";
import { AuthLayout } from "./auth-layout";

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter your name").max(200),
  password: z.string().min(8, "Use at least 8 characters").max(128, "Use at most 128 characters"),
});

type FormValues = z.infer<typeof schema>;

const signInFooter = (
  <>
    Already have an account?{" "}
    <Link to="/login" className="font-medium text-foreground hover:underline">
      Sign in
    </Link>
  </>
);

/** The page an invite link opens: shows who invited you, then creates your account. */
export function AcceptInvitePage() {
  const { hash } = useLocation();
  const token = hash.replace(/^#/, "");

  const preview = useQuery({
    queryKey: ["invite-preview", token],
    queryFn: () =>
      api<InvitePreview>("/invites/preview", {
        method: "POST",
        json: { token },
        anonymous: true,
      }),
    enabled: token.length >= 10,
    retry: false,
    staleTime: Infinity,
  });

  if (token.length < 10 || preview.isError) {
    const rateLimited = preview.error instanceof ApiError && preview.error.status === 429;
    return (
      <AuthLayout
        title={rateLimited ? "Too many attempts" : "This invite link doesn't work"}
        subtitle={
          rateLimited
            ? "Please wait a few minutes and open the link again."
            : "It may have expired, been used already, or been revoked. Ask the person who invited you for a new link."
        }
        footer={signInFooter}
      >
        <div className="flex items-center gap-3 rounded-lg border bg-surface p-4 text-sm text-muted-foreground">
          <LinkIcon className="size-4 shrink-0" aria-hidden />
          Invite links work once and expire after 7 days.
        </div>
      </AuthLayout>
    );
  }

  if (!preview.data) {
    return (
      <AuthLayout title="Checking your invite…" subtitle="This only takes a moment." footer={null}>
        <div className="space-y-4" aria-busy>
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </div>
      </AuthLayout>
    );
  }

  return <AcceptInviteForm token={token} invite={preview.data} />;
}

function AcceptInviteForm({ token, invite }: { token: string; invite: InvitePreview }) {
  const { acceptInvite } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      await acceptInvite({ token, ...values });
      navigate("/", { replace: true });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setServerError("An account with this email already exists. Sign in instead.");
      } else if (error instanceof ApiError && error.status === 400) {
        setServerError("This invite has expired or was revoked. Ask for a new link.");
      } else if (error instanceof ApiError) {
        setServerError(error.message);
      } else {
        setServerError("Can't reach the server. Check your connection and try again.");
      }
    }
  });

  const field = (name: keyof FormValues) => ({
    id: name,
    "aria-invalid": !!errors[name],
    "aria-describedby": errors[name] ? `${name}-error` : undefined,
    ...register(name),
  });

  return (
    <AuthLayout
      title={`Join ${invite.organization_name}`}
      subtitle={`You've been invited to Cairn as ${invite.role === "admin" ? "an admin" : "a member"}. Set up your account to continue.`}
      footer={signInFooter}
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {serverError && <Alert>{serverError}</Alert>}
        <FormField id="invite-email" label="Work email">
          <Input id="invite-email" type="email" value={invite.email} readOnly disabled />
        </FormField>
        <FormField id="full_name" label="Your name" error={errors.full_name?.message}>
          <Input autoComplete="name" autoFocus placeholder="Asha Verma" {...field("full_name")} />
        </FormField>
        <FormField
          id="password"
          label="Choose a password"
          error={errors.password?.message}
          hint={<span className="text-xs text-muted-foreground">8+ characters</span>}
        >
          <PasswordInput autoComplete="new-password" {...field("password")} />
        </FormField>
        <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
          Join workspace
        </Button>
      </form>
    </AuthLayout>
  );
}
