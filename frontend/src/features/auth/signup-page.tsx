import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { ApiError } from "@/lib/api-client";

import { useAuth } from "./auth-context";
import { AuthLayout } from "./auth-layout";

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter your name").max(200),
  organization_name: z.string().trim().min(1, "Enter your company name").max(200),
  email: z.email("Enter a valid email address"),
  password: z.string().min(8, "Use at least 8 characters").max(128, "Use at most 128 characters"),
});

type FormValues = z.infer<typeof schema>;

export function SignupPage() {
  const { signup } = useAuth();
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
      await signup(values);
      navigate("/", { replace: true });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setServerError("An account with this email already exists. Try signing in.");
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
      title="Create your workspace"
      subtitle="Set up your company in under a minute. You'll be the owner."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-foreground hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {serverError && <Alert>{serverError}</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="full_name" label="Your name" error={errors.full_name?.message}>
            <Input autoComplete="name" autoFocus placeholder="Asha Verma" {...field("full_name")} />
          </FormField>
          <FormField
            id="organization_name"
            label="Company"
            error={errors.organization_name?.message}
          >
            <Input
              autoComplete="organization"
              placeholder="Acme Inc."
              {...field("organization_name")}
            />
          </FormField>
        </div>
        <FormField id="email" label="Work email" error={errors.email?.message}>
          <Input
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            {...field("email")}
          />
        </FormField>
        <FormField
          id="password"
          label="Password"
          error={errors.password?.message}
          hint={<span className="text-xs text-muted-foreground">8+ characters</span>}
        >
          <PasswordInput autoComplete="new-password" {...field("password")} />
        </FormField>
        <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
          Create workspace
        </Button>
      </form>
    </AuthLayout>
  );
}
