"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

export default function LoginForm() {
  const router = useRouter();
  const [employeeId, setEmployeeId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const id = Number(employeeId);
    if (!Number.isInteger(id) || id < 1) return setError("Indiquez un numéro de salarié valide.");
    if (!password) return setError("Indiquez votre mot de passe.");
    setBusy(true);
    try {
      const r = await fetch("/api/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ employee_id: id, password }),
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
      <h1 style={{ fontSize: 20, margin: "0 0 8px" }}>Connexion</h1>
      <label>Numéro de salarié
        <input type="number" inputMode="numeric" min={1} required value={employeeId}
               onChange={(e) => setEmployeeId(e.target.value)} autoComplete="username" />
      </label>
      <label>Mot de passe
        <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)}
               autoComplete="current-password" maxLength={200} />
      </label>
      {error && <p id="login-error" className="error" role="alert">{error}</p>}
      <button className="btn" type="submit" disabled={busy}>{busy ? "Connexion…" : "Se connecter"}</button>
    </form>
  );
}
