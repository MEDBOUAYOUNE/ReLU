import { redirect } from "next/navigation";
import { getSession } from "@/lib/server";
import Chat from "./Chat";

export default async function Home() {
  const who = await getSession();
  if (!who) redirect("/login");
  return <Chat role={who.role} />;
}
