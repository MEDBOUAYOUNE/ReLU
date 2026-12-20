"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { DEMO_PROFILES } from "@/lib/demo";
import { t } from "@/lib/i18n";
import { AlertIcon, Symbol } from "../Icons";

export default function LoginForm({ demo }: { demo: boolean }) {
  const router = useRouter();
  const [employeeId, setEmployeeId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const id = Number(employeeId);
    if (!Number.isInteger(id) || id < 1) return setError("Indiquez un numéro de salarié valide.");
    if (!password) return setError("Indiquez votre mot de passe.");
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
      setError(j.detail ?? "Connexion impossible. Réessayez.");
    } catch {
      setError("Le service ne répond pas. Réessayez plus tard.");
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <form className="card login" onSubmit={submit} aria-describedby={error ? "login-error" : undefined}>
      <div className="brandline"><Symbol /><h1>Assistant RH <small>MedNumTrust</small></h1></div>
      <h2>Connexion</h2>
      {demo && (
        <div className="profiles" role="group" aria-labelledby="demo-title">
          <p className="hint" id="demo-title">Mode démo : choisissez un profil</p>
          {DEMO_PROFILES.map((p) => (
            <button key={p.id} type="button" disabled={busy} onClick={() => void login({ demo: p.id })}>
              <strong>{t.roles[p.role].name} <small>n° {p.id}</small></strong>
              <span>{t.roles[p.role].scope}</span>
            </button>
          ))}
          <p className="hint or">ou avec votre mot de passe</p>
        </div>
      )}
      <label>Numéro de salarié
        <input type="number" inputMode="numeric" min={1} required value={employeeId}
               onChange={(e) => setEmployeeId(e.target.value)} autoComplete="username" />
      </label>
      <label>Mot de passe
        <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)}
               autoComplete="current-password" maxLength={200} />
      </label>
      {error && <p id="login-error" className="state warn" role="alert"><AlertIcon />{error}</p>}
      <Button className="mt-4 w-full" type="submit" disabled={busy}>{busy ? "Connexion…" : "Se connecter"}</Button>
    </form>
  );
}
