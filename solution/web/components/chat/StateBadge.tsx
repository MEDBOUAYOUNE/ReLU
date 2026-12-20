import { AlertIcon, CheckIcon, PartialIcon, SearchIcon } from "@/app/Icons";
import { Badge } from "@/components/ui/badge";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export type State = "ok" | "partial" | "notFound" | "error";

const LOOK = {
  ok: { icon: CheckIcon, colours: "bg-ok-soft text-ok" },
  partial: { icon: PartialIcon, colours: "bg-warn-soft text-warn" },
  notFound: { icon: SearchIcon, colours: "bg-bg text-muted ring-1 ring-line ring-inset" },
  error: { icon: AlertIcon, colours: "bg-error-soft text-error" },
} as const;

/** Always an icon and words, never colour alone. */
export function StateBadge({ state, label, className }: { state: State; label?: string; className?: string }) {
  const { icon: Icon, colours } = LOOK[state];
  return <Badge className={cn(colours, className)}><Icon />{label ?? t.states[state]}</Badge>;
}
