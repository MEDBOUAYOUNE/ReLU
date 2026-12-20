import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { z } from "zod";
import { DEMO_PROFILES } from "@/lib/demo";
import { COOKIE, DEMO_LOGIN, DEMO_PASSWORD, SECURE_COOKIE, SESSION_SECONDS, internalFetch, safeDetail } from "@/lib/server";

const Body = z.union([
  z.strictObject({ employee_id: z.number().int().min(1).max(100000), password: z.string().min(1).max(200) }),
  z.strictObject({ demo: z.number().int() }),     // a demo card: no password in the browser
]);

export async function POST(req: Request) {
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ detail: "Requête invalide." }, { status: 400 });

  let login = parsed.data;
  if ("demo" in login) {
    const id = login.demo;
    if (!DEMO_LOGIN || !DEMO_PROFILES.some((p) => p.id === id)) {
      return NextResponse.json({ detail: "Connexion démo non disponible." }, { status: 403 });
    }
    login = { employee_id: id, password: DEMO_PASSWORD };
  }
  // Both ways go through the same password check and get the same kind of session.
  const r = await internalFetch("/internal/login", { body: login });
  if (!r.ok) {
    return NextResponse.json({ detail: await safeDetail(r, "Connexion impossible. Réessayez.") }, { status: r.status });
  }
  const j = (await r.json()) as { employee_id: number; role: string; token: string };
  (await cookies()).set(COOKIE, j.token, {
    httpOnly: true, sameSite: "strict", secure: SECURE_COOKIE, path: "/", maxAge: SESSION_SECONDS,
  });
  return NextResponse.json({ employee_id: j.employee_id, role: j.role });
}
