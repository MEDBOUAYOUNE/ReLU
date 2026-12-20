"use client";

import { useTheme } from "next-themes";
import { ThemeIcon } from "@/app/Icons";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { t } from "@/lib/i18n";

/** Follows the OS until the first click. */
export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="icon" type="button" aria-label={t.nav.theme}
                onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}><ThemeIcon /></Button>
      </TooltipTrigger>
      <TooltipContent>{t.nav.theme}</TooltipContent>
    </Tooltip>
  );
}
