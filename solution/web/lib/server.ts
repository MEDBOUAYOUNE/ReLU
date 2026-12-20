// Server-only helpers. Nothing here is sent to the browser.
import { cookies } from "next/headers";

export const COOKIE = "relu_session";
export const SESSION_SECONDS = 8 * 60 * 60;
const API = process.env.API_URL ?? "http://127.0.0.1:8000";
const INTERNAL = process.env.INTERNAL_TOKEN ?? "";
export const SECURE_COOKIE = process.env.SECURE_COOKIES === "1";
// One-click demo login. Off unless DEMO_LOGIN=1. The password stays on the server.
export const DEMO_PASSWORD = process.env.DEMO_PASSWORD ?? "";
export const DEMO_LOGIN = process.env.DEMO_LOGIN === "1" && DEMO_PASSWORD !== "";

export type Role = "employee" | "manager" | "hr_admin";
export type Who = { employee_id: number; role: Role; token: string };

/** Call the API from the server. The internal token is added here and never reaches the browser. */
export function apiFetch(path: string, init: { method?: string; body?: unknown; headers?: Record<string, string> } = {}) {
  return fetch(API + path, {
    method: init.method ?? "POST",
    headers: { "Content-Type": "application/json", ...init.headers },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
    cache: "no-store",
  });
}

export function internalFetch(path: string, init: { method?: string; body?: unknown; user?: number } = {}) {
  const headers: Record<string, string> = { "X-Internal-Token": INTERNAL };
  if (init.user !== undefined) headers["X-Internal-User"] = String(init.user);
  return apiFetch(path, { ...init, headers });
}

/** The logged-in user, or null. Checked on the server at every page and route that needs it. */
export async function getSession(): Promise<Who | null> {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) return null;
  const r = await internalFetch("/internal/session", { body: { token } });
  if (!r.ok) return null;
  const j = (await r.json()) as { employee_id: number; role: Role };
  return { employee_id: j.employee_id, role: j.role, token };
}

/** A short, safe message from an API error. Only our own detail texts are passed on. */
export async function safeDetail(r: Response, fallback: string): Promise<string> {
  if (r.status >= 500) return fallback;
  try {
    const j = (await r.json()) as { detail?: unknown };
    return typeof j.detail === "string" ? j.detail : fallback;
  } catch {
    return fallback;
  }
}
