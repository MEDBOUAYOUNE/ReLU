import { Fragment } from "react";
import { cn } from "@/lib/utils";
import { SourceChip } from "./SourceChip";
import type { Source } from "./types";

type Props = {
  text: string;
  sources?: Source[];
  badge?: React.ReactNode;      // a StateBadge, above the text
  children?: React.ReactNode;   // feedback, below the sources
  className?: string;
};

function Ref({ n }: { n: number }) {
  return <sup className="ml-0.5 text-[11px] font-semibold text-accent">[{n}]</sup>;
}

/** An answer with numbered sources. "[1]" in the text becomes a reference. Without any, the references follow the text.
    The text is escaped by React. Never use dangerouslySetInnerHTML for answers. */
export function AnswerBubble({ text, sources = [], badge, children, className }: Props) {
  const parts = text.split(/\[(\d{1,2})\]/);      // odd positions hold the numbers
  const isRef = (i: number) => i % 2 === 1 && Number(parts[i]) >= 1 && Number(parts[i]) <= sources.length;
  const inline = parts.some((_, i) => isRef(i));
  return (
    <div className={cn("w-fit max-w-[85%] rounded-[14px_14px_14px_4px] border border-line bg-bg px-4 py-3", className)}>
      {badge && <div className="mb-2">{badge}</div>}
      <div className="wrap-anywhere whitespace-pre-wrap">
        {parts.map((p, i) => <Fragment key={i}>{isRef(i) ? <Ref n={Number(p)} /> : i % 2 === 1 ? `[${p}]` : p}</Fragment>)}
        {!inline && sources.map((_, i) => <Ref key={i} n={i + 1} />)}
      </div>
      {sources.length > 0 && (
        <div className="mt-2.5 flex flex-col items-start gap-1.5">
          {sources.map((s, i) => <SourceChip key={i} source={s} n={i + 1} />)}
        </div>
      )}
      {children}
    </div>
  );
}
