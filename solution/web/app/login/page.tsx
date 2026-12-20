import { redirect } from "next/navigation";
import { DEMO_LOGIN, getSession } from "@/lib/server";
import LoginForm from "./LoginForm";

export default async function LoginPage() {
  if (await getSession()) redirect("/");
  return (
    <main>
      <LoginForm demo={DEMO_LOGIN} />
    </main>
  );
}
