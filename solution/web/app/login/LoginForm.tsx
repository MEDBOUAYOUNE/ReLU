"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { DEMO_PROFILES } from "@/lib/demo";
import { t } from "@/lib/i18n";
import { AlertIcon, ArrowIcon, RoleIcon } from "../Icons";

export default function LoginForm({ demo }: { demo: boolean }) {
  const router = useRouter();
  const [employeeId, setEmployeeId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [manual, setManual] = useState(!demo);     // the password form; demo profiles come first when they are on

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const id = Number(employeeId);
    if (!Number.isInteger(id) || id < 1) return setError(t.login.idMissing);
    if (!password) return setError(t.login.secretMissing);
    void login({ employee_id: id, password });
  }

  async function login(body: { employee_id: number; password: string } | { demo: number }) {
    setError(null);
    setBusy(true);
    try {
      const r = await fetch("/api/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (r.ok) {
        // Start a fresh conversation: an id left by the previous person in this tab belongs to them (key as in Chat.tsx).
        sessionStorage.removeItem("relu-session-id");
        router.replace("/");
        router.refresh();
        return;
      }
      const j = (await r.json().catch(() => ({}))) as { detail?: string };
      setError(j.detail ?? t.login.failed);
    } catch {
      setError(t.errors.service);
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  const failure = error && <p id="login-error" className="state warn" role="alert"><AlertIcon />{error}</p>;
  return (
    <>
      <h2 className="m-0 text-h1">{t.login.title}</h2>
      <p className="mb-5 text-muted">{manual ? t.login.password : t.login.demo}</p>
      {manual ? (
        <form className="grid gap-4" onSubmit={submit} aria-describedby={error ? "login-error" : undefined}>
          <label className="grid gap-1 text-small font-medium">{t.login.id}
            <input className="text-body" type="number" inputMode="numeric" min={1} required value={employeeId}
                   onChange={(e) => setEmployeeId(e.target.value)} autoComplete="username" />
          </label>
          <label className="grid gap-1 text-small font-medium">{t.login.secret}
            <input className="text-body" type="password" required value={password} onChange={(e) => setPassword(e.target.value)}
                   autoComplete="current-password" maxLength={200} />
          </label>
          {failure}
          <Button type="submit" disabled={busy}>{busy ? t.login.busy : t.login.submit}</Button>
        </form>
      ) : (
        <>
          <div className="profiles">
            {DEMO_PROFILES.map((p) => (
              <button key={p.id} type="button" disabled={busy} onClick={() => void login({ demo: p.id })}>
                <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-brand-soft text-brand"><RoleIcon role={p.role} /></span>
                <span>
                  <strong className="block font-semibold">{t.roles[p.role].name}</strong>
                  <span className="text-small text-muted">{t.roles[p.role].scope}</span>
                </span>
                <ArrowIcon />
              </button>
            ))}
          </div>
          {failure}
        </>
      )}
      {demo && (
        <Button className="mt-4" variant="link" size="inline" type="button" disabled={busy}
                onClick={() => { setError(null); setManual(!manual); }}>{manual ? t.login.toDemo : t.login.toPassword}</Button>
      )}
    </>
  );
}
