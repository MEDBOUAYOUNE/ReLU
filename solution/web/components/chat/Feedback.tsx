"use client";

import { useId, useState } from "react";
import { ThumbIcon } from "@/app/Icons";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogTitle } from "@/components/ui/dialog";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { t } from "@/lib/i18n";
import { StateBadge } from "./StateBadge";

type Props = { done?: boolean; onSend: (rating: 1 | -1, correction?: string) => void };

function Vote({ down, onClick }: { down?: boolean; onClick: () => void }) {
  const label = down ? t.feedback.down : t.feedback.up;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="icon" type="button" aria-label={label} onClick={onClick}><ThumbIcon down={down} /></Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

export function Feedback({ done, onSend }: Props) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const field = useId();
  if (done) return <StateBadge state="ok" label={t.feedback.thanks} className="mt-2.5" />;
  return (
    <div className="mt-2 -ml-1.5 flex gap-1">
      <Vote onClick={() => onSend(1)} />
      <Vote down onClick={() => setOpen(true)} />
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogTitle>{t.feedback.title}</DialogTitle>
          <DialogDescription>{t.feedback.text}</DialogDescription>
          <label htmlFor={field} className="text-small font-medium">{t.feedback.label}</label>
          <textarea id={field} rows={3} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} />
          <DialogFooter>
            <DialogClose asChild><Button variant="outline" size="sm" type="button">{t.feedback.cancel}</Button></DialogClose>
            <Button size="sm" type="button" onClick={() => { setOpen(false); onSend(-1, text.trim() || undefined); }}>{t.feedback.send}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
