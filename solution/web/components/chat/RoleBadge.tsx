import { Badge } from "@/components/ui/badge";
import { t } from "@/lib/i18n";
import type { Role } from "@/lib/roles";

/** Who is asking, and what this role can see. */
export function RoleBadge({ role }: { role: Role }) {
  const { name, scope } = t.roles[role];
  return (
    <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-0.5">
      <Badge className="rounded-full bg-brand-soft py-0.5 text-label text-brand">{name}</Badge>
      <span className="text-label text-muted">{scope}</span>
    </span>
  );
}
