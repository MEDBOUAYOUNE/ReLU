"use client";

import { useId } from "react";
import { SourceIcon } from "@/app/Icons";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { ScrollArea } from "@/components/ui/scroll-area";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { Cell, Source } from "./types";

const MAX_ROWS = 50;

/** "RH-Politiques/Politique_Conges_2026.pdf" becomes "Politique Conges 2026". The full path is shown in the popover. */
const shortName = (path: string) => (path.split("/").at(-1) ?? path).replace(/\.\w+$/, "").replaceAll("_", " ");

/** French names of the tables read by a query. */
function tablesOf(sql: string): string {
  const names = [...sql.matchAll(/\b(?:from|join)\s+(?:\w+\.)?(\w+)/gi)].map((m) => t.source.tableNames[m[1].toLowerCase()]);
  return [...new Set(names.filter(Boolean))].join(", ");
}

function show(v: Cell) {
  return v === null ? "—" : typeof v === "number" ? v.toLocaleString("fr-FR", { useGrouping: false }) : String(v);
}

function Line({ name, children }: { name: string; children: React.ReactNode }) {
  return <p className="wrap-anywhere"><span className="text-muted">{name} : </span>{children}</p>;
}

function DocumentBody({ source }: { source: Extract<Source, { kind: "document" }> }) {
  return (
    <>
      <blockquote className="mb-3 border-l-2 border-accent pl-3 whitespace-pre-wrap">{source.excerpt || t.source.noExcerpt}</blockquote>
      <Line name={t.source.document}>{source.document}</Line>
      {source.section && <Line name={t.source.section}>{source.section}</Line>}
    </>
  );
}

function DatabaseBody({ source }: { source: Extract<Source, { kind: "database" }> }) {
  const { sql, columns = [], rows } = source;
  const tables = tablesOf(sql);
  const right = (i: number) => cn(typeof rows?.[0]?.[i] === "number" && "text-right");
  return (
    <>
      {!rows && <p className="mb-2">{t.source.rowsGone}</p>}
      {rows && rows.length > 0 && (
        <ScrollArea label={t.source.rowsTitle} className="mb-2 max-h-56">
          <table>
            <thead><tr>{columns.map((c, i) => <th key={i} scope="col" className={right(i)}>{c}</th>)}</tr></thead>
            <tbody>{rows.slice(0, MAX_ROWS).map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={right(j)}>{show(v)}</td>)}</tr>)}</tbody>
          </table>
        </ScrollArea>
      )}
      {rows && rows.length > MAX_ROWS && <p className="mb-2">{t.source.firstRows(MAX_ROWS)}</p>}
      {tables && <Line name={t.source.tables}>{tables}</Line>}
      <p className="mt-2 text-muted">{t.source.query}</p>
      <pre className="mt-1 max-h-40 overflow-auto rounded-sm bg-surface p-2 font-mono text-label whitespace-pre-wrap" tabIndex={0}
           role="region" aria-label={t.source.query}>{sql}</pre>
    </>
  );
}

/** Blue chip that opens the evidence behind an answer. Blue is only used for sources. */
export function SourceChip({ source, n }: { source: Source; n?: number }) {
  const title = useId();
  const name = source.kind === "document"
    ? [shortName(source.document), source.section].filter(Boolean).join(" · ")
    : [t.source.database, tablesOf(source.sql), source.rows && t.source.rows(source.rows.length)].filter(Boolean).join(" · ");
  return (
    <Popover>
      <PopoverTrigger className="inline-flex max-w-full cursor-pointer items-center gap-1.5 rounded-sm bg-accent-soft px-2.5 py-1 text-left text-small text-accent hover:underline data-[state=open]:underline">
        <SourceIcon />
        <span className="wrap-anywhere">{n !== undefined && <span className="font-semibold">[{n}] </span>}{t.source.label} {name}</span>
      </PopoverTrigger>
      <PopoverContent aria-labelledby={title}>
        <p id={title} className="mb-2 font-semibold text-accent">{t.source.label} {name}</p>
        {source.kind === "document" ? <DocumentBody source={source} /> : <DatabaseBody source={source} />}
      </PopoverContent>
    </Popover>
  );
}
