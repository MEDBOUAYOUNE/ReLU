import { redirect } from "next/navigation";
import { DataBanner } from "@/components/chat/DataBanner";
import { t } from "@/lib/i18n";
import { DEMO_LOGIN, getSession } from "@/lib/server";
import { SourceIcon, Symbol } from "../Icons";
import LoginForm from "./LoginForm";

/** The brand symbol, drawn large: an answer held between two brackets. */
function Bracketed({ children }: { children: React.ReactNode }) {
  const bracket = "absolute inset-y-0 w-5 border-y-4 border-current";
  return (
    <div className="relative px-9 py-7">
      <span aria-hidden="true" className={`${bracket} left-0 border-l-4`} />
      <span aria-hidden="true" className={`${bracket} right-0 border-r-4`} />
      {children}
    </div>
  );
}

export default async function LoginPage() {
  if (await getSession()) redirect("/");
  return (
    <main className="grid min-h-dvh max-w-none grid-cols-1 grid-rows-[auto_1fr] p-0 lg:grid-cols-[1.15fr_1fr] lg:grid-rows-1">
      <section className="flex flex-col justify-between gap-8 bg-brand px-6 py-6 text-on-brand lg:px-14 lg:py-10 dark:bg-brand-soft dark:text-ink">
        <div className="flex items-center gap-2.5 font-head text-h2 font-semibold">
          <span className="rounded-[7px] ring-1 ring-current/40"><Symbol /></span>
          <span>{t.app.name} <span className="font-body text-small font-normal">{t.app.company}</span></span>
        </div>
        <h1 className="m-0 max-w-[15ch] text-[clamp(28px,4vw,54px)] leading-[1.06] tracking-[-0.03em] text-balance max-lg:max-w-none">
          {t.login.headline}
        </h1>
        <div className="max-w-[440px] max-lg:hidden">
          <Bracketed>
            <p className="mb-1.5">{t.login.sampleQuestion}</p>
            <p className="mb-3 font-head text-h1 leading-tight font-semibold">{t.login.sampleAnswer}</p>
            <p className="inline-flex items-center gap-1.5 rounded-sm bg-accent-soft px-2.5 py-1 text-small text-accent">
              <SourceIcon />{t.source.label} {t.login.sampleSource}
            </p>
          </Bracketed>
        </div>
      </section>
      <div className="flex flex-col bg-surface">
        <div className="m-auto w-full max-w-[460px] px-6 py-8"><LoginForm demo={DEMO_LOGIN} /></div>
        <DataBanner className="border-0 pb-4" />
      </div>
    </main>
  );
}
