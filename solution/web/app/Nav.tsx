"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Symbol } from "./Icons";

const LABEL: Record<string, string> = { employee: "Salarié", manager: "Manager", hr_admin: "RH" };

export default function Nav({ role, dashboard }: { role: string; dashboard?: boolean }) {
  const router = useRouter();
  async function logout() {
    await fetch("/api/logout", { method: "POST" });
    sessionStorage.removeItem("relu-session-id"); // forget this person's conversation (key as in Chat.tsx)
    router.replace("/login");
    router.refresh();
  }
  return (
    <header className="top">
      <div className="brandline"><Symbol /><h1>Assistant RH <small>MedNumTrust</small></h1></div>
      <nav>
        <span className="role">{LABEL[role] ?? role}</span>
        {role === "hr_admin" && !dashboard && <Link href="/dashboard">Tableau de bord</Link>}
        {dashboard && <Link href="/">Retour au chat</Link>}
        <button className="link" type="button" onClick={logout}>Se déconnecter</button>
      </nav>
    </header>
  );
}
