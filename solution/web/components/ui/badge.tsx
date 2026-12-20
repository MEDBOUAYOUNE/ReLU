import * as React from "react";
import { cn } from "@/lib/utils";

/** A small label. The caller gives the colours, always a token and its soft version. */
function Badge({ className, ...props }: React.ComponentProps<"span">) {
  return (
    <span data-slot="badge"
          className={cn("inline-flex w-fit max-w-full items-center gap-1.5 rounded-sm px-2.5 py-1 text-small font-medium", className)}
          {...props} />
  );
}

export { Badge };
