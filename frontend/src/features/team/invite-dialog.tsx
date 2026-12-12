import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Copy, MailCheck } from "lucide-react";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api-client";
import type { AssignableRole, CreatedInvite } from "@/lib/api-types";
import { cn } from "@/lib/utils";

import { ROLE_DESCRIPTIONS, inviteLink, useCreateInvite } from "./team-api";

const schema = z.object({
  email: z.email("Enter a valid email address"),
  role: z.enum(["member", "admin"]),
});

type FormValues = z.infer<typeof schema>;

const ROLES: { value: AssignableRole; label: string }[] = [
  { value: "member", label: "Member" },
  { value: "admin", label: "Admin" },
];

const dateFormat = new Intl.DateTimeFormat("en", { day: "numeric", month: "short" });

export function InviteDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [created, setCreated] = useState<CreatedInvite | null>(null);

  const close = (next: boolean) => {
    onOpenChange(next);
    if (!next) setCreated(null); // the link is never shown again after closing
  };

  return (
    <Dialog
      open={open}
      onOpenChange={close}
      title={created ? "Invite link ready" : "Invite people"}
      description={
        created
          ? undefined
          : "They'll set their own password and join your workspace with the role you pick."
      }
    >
      {created ? (
        <InviteCreated
          invite={created}
          onAnother={() => setCreated(null)}
          onDone={() => close(false)}
        />
      ) : (
        <InviteForm onCreated={setCreated} onCancel={() => close(false)} />
      )}
    </Dialog>
  );
}

function InviteForm({
  onCreated,
  onCancel,
}: {
  onCreated: (invite: CreatedInvite) => void;
  onCancel: () => void;
}) {
  const createInvite = useCreateInvite();
  const [serverError, setServerError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: { role: "member" } });
  const role = useWatch({ control, name: "role" });

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      onCreated(await createInvite.mutateAsync(values));
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : "Couldn't create the invite.");
    }
  });

  return (
    <form onSubmit={onSubmit} className="space-y-5" noValidate>
      {serverError && <Alert>{serverError}</Alert>}
      <FormField id="invite-email" label="Email address" error={errors.email?.message}>
        <Input
          id="invite-email"
          type="email"
          autoFocus
          autoComplete="off"
          placeholder="colleague@company.com"
          aria-invalid={!!errors.email}
          aria-describedby={errors.email ? "invite-email-error" : undefined}
          {...register("email")}
        />
      </FormField>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Role</legend>
        <div role="radiogroup" className="grid gap-2 sm:grid-cols-2">
          {ROLES.map((option) => {
            const selected = role === option.value;
            return (
              <button
                key={option.value}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => setValue("role", option.value)}
                className={cn(
                  "rounded-lg border p-3 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  selected
                    ? "border-primary bg-accent/60 ring-1 ring-primary"
                    : "bg-surface hover:bg-muted",
                )}
              >
                <span className="flex items-center justify-between text-sm font-medium">
                  {option.label}
                  <span
                    aria-hidden
                    className={cn(
                      "grid size-4 place-items-center rounded-full border",
                      selected && "border-primary bg-primary",
                    )}
                  >
                    {selected && <span className="size-1.5 rounded-full bg-white" />}
                  </span>
                </span>
                <span className="mt-1 block text-xs text-muted-foreground">
                  {ROLE_DESCRIPTIONS[option.value]}
                </span>
              </button>
            );
          })}
        </div>
      </fieldset>

      <div className="flex justify-end gap-2 pt-1">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" loading={createInvite.isPending}>
          Create invite link
        </Button>
      </div>
    </form>
  );
}

function InviteCreated({
  invite,
  onAnother,
  onDone,
}: {
  invite: CreatedInvite;
  onAnother: () => void;
  onDone: () => void;
}) {
  const link = inviteLink(invite.token);
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false); // clipboard blocked: the link is still selectable in the box
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-3 rounded-lg border bg-muted/40 p-3">
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-success/10 text-success">
          <MailCheck className="size-4" aria-hidden />
        </span>
        <p className="text-sm">
          Send this link to <span className="font-medium">{invite.email}</span>. It joins them as{" "}
          {invite.role === "admin" ? "an admin" : "a member"}, works once, and expires on{" "}
          {dateFormat.format(new Date(invite.expires_at))}.
        </p>
      </div>

      <div className="space-y-1.5">
        <label htmlFor="invite-link" className="text-sm font-medium">
          Invite link
        </label>
        <div className="flex gap-2">
          <Input
            id="invite-link"
            readOnly
            value={link}
            onFocus={(event) => event.currentTarget.select()}
            className="font-mono text-xs"
          />
          <Button type="button" variant="secondary" onClick={() => void copy()}>
            {copied ? <Check /> : <Copy />}
            {copied ? "Copied" : "Copy"}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">
          For security, this link is only shown now. If it&apos;s lost, revoke it and create a new
          one.
        </p>
      </div>

      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onAnother}>
          Invite another
        </Button>
        <Button type="button" onClick={onDone}>
          Done
        </Button>
      </div>
    </div>
  );
}
