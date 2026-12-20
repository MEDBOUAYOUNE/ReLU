import { redirect } from "next/navigation";
import { DataBanner } from "@/components/chat/DataBanner";
import { DEMO_LOGIN, getSession } from "@/lib/server";
import LoginForm from "./LoginForm";

export default async function LoginPage() {
  if (await getSession()) redirect("/");
  return (
    <>
      <header><DataBanner /></header>
      <main><LoginForm demo={DEMO_LOGIN} /></main>
    </>
  );
}
