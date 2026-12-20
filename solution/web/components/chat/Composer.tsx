"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { t } from "@/lib/i18n";

type Props = {
  onSend: (question: string) => void;
  onNew?: () => void;           // "Nouvelle conversation"; no button without it
  busy?: boolean;               // an answer is on its way: typing is allowed, sending is not
  disabled?: boolean;
  notice?: React.ReactNode;
};

export function Composer({ onSend, onNew, busy = false, disabled = false, notice }: Props) {
  const [text, setText] = useState("");
  function submit(e: React.FormEvent) {
    e.preventDefault();
    const question = text.trim();
    if (!question || busy || disabled) return;
    setText("");
    onSend(question);
  }
  return (
    <div className="grid grid-cols-1 gap-2">
      {notice}
      <form className="flex gap-2" onSubmit={submit}>
        <input className="min-w-0 flex-1" aria-label={t.composer.label} placeholder={t.composer.placeholder} maxLength={4000}
               value={text} onChange={(e) => setText(e.target.value)} autoComplete="off" required disabled={disabled} />
        <Button type="submit" disabled={busy || disabled}>{t.composer.send}</Button>
      </form>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-small text-muted">
        <span>{t.composer.hint}</span>
        {onNew && <Button variant="link" size="inline" type="button" onClick={onNew} disabled={busy}>{t.composer.newConversation}</Button>}
      </div>
    </div>
  );
}
