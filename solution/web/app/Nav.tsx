"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { DataBanner } from "@/components/chat/DataBanner";
import { RoleBadge } from "@/components/chat/RoleBadge";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button } from "@/components/ui/button";
import { t } from "@/lib/i18n";
import type { Role } from "@/lib/roles";
import { Symbol } from "./Icons";

export default function Nav({ role, dashboard }: { role: Role; dashboard?: boolean }) {
  const router = useRouter();
  async function logout() {
    await fetch("/api/logout", { method: "POST" });
    sessionStorage.removeItem("relu-session-id"); // forget this person's conversation (key as in Chat.tsx)
    router.replace("/login");
    router.refresh();
  }
  return (
    <header>
      <div className="top">
        <div className="brandline"><Symbol /><h1>{t.app.name} <small>{t.app.company}</small></h1></div>
        <nav>
          <RoleBadge role={role} />
          {role === "hr_admin" && !dashboard && <Link href="/dashboard">{t.nav.dashboard}</Link>}
          {dashboard && <Link href="/">{t.nav.chat}</Link>}
          <Button variant="link" size="inline" type="button" onClick={logout}>{t.nav.logout}</Button>
          <ThemeToggle />
        </nav>
      </div>
      <DataBanner />
    </header>
  );
}
