import { Crown, Shield } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { Role } from "@/lib/api-types";

export function RoleBadge({ role }: { role: Role }) {
  if (role === "owner") {
    return (
      <Badge tone="info">
        <Crown className="size-3" aria-hidden /> Owner
      </Badge>
    );
  }
  if (role === "admin") {
    return (
      <Badge tone="info">
        <Shield className="size-3" aria-hidden /> Admin
      </Badge>
    );
  }
  return <Badge>Member</Badge>;
}
