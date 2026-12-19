import { NextResponse } from "next/server";
import { z } from "zod";
import { apiFetch, getSession, safeDetail } from "@/lib/server";

const Body = z.object({
  session_id: z.string().regex(/^[A-Za-z0-9_-]{8,100}$/),
  message_id: z.string().uuid().nullable().optional(),
  rating: z.union([z.literal(-1), z.literal(1)]).nullable().optional(),
  correction: z.string().max(2000).nullable().optional(),
});

export async function POST(req: Request) {
  const who = await getSession();
  if (!who) return NextResponse.json({ detail: "Connexion requise." }, { status: 401 });

  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ detail: "Retour invalide." }, { status: 400 });

  const r = await apiFetch("/feedback", {
    body: { ...parsed.data, user: { employee_id: who.employee_id, role: who.role } },
  });
  if (!r.ok) {
    return NextResponse.json({ detail: await safeDetail(r, "Le retour n'a pas pu être envoyé.") }, { status: r.status });
  }
  return NextResponse.json(await r.json());
}
