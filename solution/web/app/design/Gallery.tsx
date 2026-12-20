"use client";

import { useId, useState } from "react";
import { Symbol } from "@/app/Icons";
import { AnswerBubble } from "@/components/chat/AnswerBubble";
import { Composer } from "@/components/chat/Composer";
import { DataBanner } from "@/components/chat/DataBanner";
import { Feedback } from "@/components/chat/Feedback";
import { RefusalCard } from "@/components/chat/RefusalCard";
import { RoleBadge } from "@/components/chat/RoleBadge";
import { SourceChip } from "@/components/chat/SourceChip";
import { StateBadge } from "@/components/chat/StateBadge";
import type { Source } from "@/components/chat/types";
import { UserBubble } from "@/components/chat/UserBubble";
import { Button } from "@/components/ui/button";
import { PortalProvider } from "@/components/ui/portal";
import { t } from "@/lib/i18n";

const POLICY: Source = {
  kind: "document", document: "Exemples/Politique_Absences_Maladie.pdf", section: "§ 2.1",
  excerpt: "Exemple : le salarié prévient son manager le jour même et envoie son arrêt de travail sous 48 heures.",
};
const TABLE: Source = {
  kind: "database", sql: "SELECT site, jours_restants FROM leave_balances WHERE annee = 2026",
  columns: ["site", "jours_restants"], rows: [["Lyon", 14.5], ["Paris", 3], ["Tunis", null]],
};

function Block({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-2">
      <h3 className="m-0 font-mono text-label font-normal text-muted">{name}</h3>
      {children}
    </div>
  );
}

export default function Gallery({ theme, title }: { theme: "light" | "dark"; title: string }) {
  const [panel, setPanel] = useState<HTMLElement | null>(null);
  const heading = useId();
  return (
    <section ref={setPanel} data-theme={theme} aria-labelledby={heading}
             className="grid min-w-0 grid-cols-1 gap-5 rounded-md border border-line bg-surface p-5 font-body text-ink">
      <PortalProvider value={panel}>
        <div className="flex items-center gap-2.5"><Symbol /><h2 id={heading} className="m-0 text-h2">{title}</h2></div>
        <Block name="DataBanner"><DataBanner /></Block>
        <Block name="RoleBadge">
          <div className="grid gap-1.5"><RoleBadge role="employee" /><RoleBadge role="manager" /><RoleBadge role="hr_admin" /></div>
        </Block>
        <Block name="StateBadge">
          <div className="flex flex-wrap gap-2">
            <StateBadge state="ok" /><StateBadge state="partial" /><StateBadge state="notFound" /><StateBadge state="error" />
          </div>
        </Block>
        <Block name="UserBubble"><UserBubble text="Que faire si je suis malade un lundi ?" /></Block>
        <Block name="AnswerBubble + Feedback">
          <AnswerBubble text={"Prévenez votre manager le jour même.[1] Il vous reste 14,5 jours de congés.[2]"} sources={[POLICY, TABLE]}>
            <Feedback onSend={() => {}} />
          </AnswerBubble>
        </Block>
        <Block name="AnswerBubble + StateBadge">
          <AnswerBubble text={t.errors.service} badge={<StateBadge state="error" />} />
        </Block>
        <Block name="SourceChip">
          <div className="flex flex-wrap gap-2"><SourceChip source={POLICY} /><SourceChip source={TABLE} /></div>
        </Block>
        <Block name="RefusalCard">
          <RefusalCard reason="La rémunération d'un autre salarié est confidentielle. Je peux vous indiquer votre propre salaire." />
        </Block>
        <Block name="Button">
          <div className="flex flex-wrap items-center gap-2">
            <Button>{t.composer.send}</Button><Button disabled>{t.composer.send}</Button>
            <Button variant="outline" size="sm">{t.feedback.cancel}</Button>
            <Button variant="link" size="inline">{t.composer.newConversation}</Button>
          </div>
        </Block>
        <Block name="Composer"><Composer onSend={() => {}} onNew={() => {}} /></Block>
      </PortalProvider>
    </section>
  );
}
