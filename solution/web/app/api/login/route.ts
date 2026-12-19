import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { z } from "zod";
import { COOKIE, SECURE_COOKIE, SESSION_SECONDS, internalFetch, safeDetail } from "@/lib/server";

const Body = z.object({
  employee_id: z.number().int().min(1).max(100000),
  password: z.string().min(1).max(200),
});

export async function POST(req: Request) {
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ detail: "Requête invalide." }, { status: 400 });

  const r = await internalFetch("/internal/login", { body: parsed.data });
  if (!r.ok) {
    return NextResponse.json({ detail: await safeDetail(r, "Connexion impossible. Réessayez.") }, { status: r.status });
  }
  const j = (await r.json()) as { employee_id: number; role: string; token: string };
  (await cookies()).set(COOKIE, j.token, {
    httpOnly: true, sameSite: "strict", secure: SECURE_COOKIE, path: "/", maxAge: SESSION_SECONDS,
  });
  return NextResponse.json({ employee_id: j.employee_id, role: j.role });
}
