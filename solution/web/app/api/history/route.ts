import { NextResponse } from "next/server";
import { z } from "zod";
import { getSession, internalFetch, safeDetail } from "@/lib/server";

const SessionId = z.string().regex(/^[A-Za-z0-9_-]{8,100}$/);

// Only this user's own conversation: the API checks the employee id that the server took from the session.
export async function GET(req: Request) {
  const who = await getSession();
  if (!who) return NextResponse.json({ detail: "Connexion requise." }, { status: 401 });

  const parsed = SessionId.safeParse(new URL(req.url).searchParams.get("session_id"));
  if (!parsed.success) return NextResponse.json({ detail: "Conversation invalide." }, { status: 400 });

  const r = await internalFetch("/internal/history", {
    body: { session_id: parsed.data, employee_id: who.employee_id },
  });
  if (!r.ok) {
    return NextResponse.json({ detail: await safeDetail(r, "L'historique n'est pas disponible.") }, { status: r.status });
  }
  return NextResponse.json(await r.json());
}
