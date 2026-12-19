import { redirect } from "next/navigation";
import { getSession } from "@/lib/server";
import LoginForm from "./LoginForm";

export default async function LoginPage() {
  if (await getSession()) redirect("/");
  return (
    <main>
      <LoginForm />
    </main>
  );
}
