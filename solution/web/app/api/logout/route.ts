import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { COOKIE, internalFetch } from "@/lib/server";

export async function POST() {
  const jar = await cookies();
  const token = jar.get(COOKIE)?.value;
  if (token) await internalFetch("/internal/logout", { body: { token } }).catch(() => null);
  jar.delete({ name: COOKIE, path: "/", sameSite: "strict" });
  return NextResponse.json({ ok: true });
}
