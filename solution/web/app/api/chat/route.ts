import { NextResponse } from "next/server";
import { z } from "zod";
import { apiFetch, getSession, safeDetail } from "@/lib/server";

// The identity is filled in here, from the server session. The browser cannot choose it.
const Body = z.object({
  session_id: z.string().regex(/^[A-Za-z0-9_-]{8,100}$/),
  message: z.string().trim().min(1).max(4000),
});

export async function POST(req: Request) {
  const who = await getSession();
  if (!who) return NextResponse.json({ detail: "Connexion requise." }, { status: 401 });

  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ detail: "Question invalide." }, { status: 400 });

  const r = await apiFetch("/chat", {
    body: { session_id: parsed.data.session_id, message: parsed.data.message,
            user: { employee_id: who.employee_id, role: who.role } },
  });
  if (!r.ok) {
    return NextResponse.json({ detail: await safeDetail(r, "Le service ne répond pas. Réessayez plus tard.") }, { status: r.status });
  }
  return NextResponse.json(await r.json());
}
