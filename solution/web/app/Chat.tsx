"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AnswerBubble } from "@/components/chat/AnswerBubble";
import { Composer } from "@/components/chat/Composer";
import { Feedback } from "@/components/chat/Feedback";
import { RefusalCard } from "@/components/chat/RefusalCard";
import { StateBadge } from "@/components/chat/StateBadge";
import type { Cell, Source } from "@/components/chat/types";
import { UserBubble } from "@/components/chat/UserBubble";
import { t } from "@/lib/i18n";
import type { Role } from "@/lib/roles";
import { ArrowIcon } from "./Icons";
import Nav from "./Nav";

type ApiSource = { source_id?: string; locator?: string; snippet?: string };
type SqlResult = { columns: string[]; rows: Cell[][] };
type Entry = {
  id: number;
  who: "user" | "bot";
  text: string;
  waiting?: boolean;
  error?: boolean;
  refused?: boolean;
  clarify?: boolean;
  sources?: Source[];
  messageId?: string;
  rated?: boolean;
};
type Stored = { message_id: string; question: string; answer: string; refused: boolean; sources: ApiSource[];
                sql: string | null; rating: number | null };

const SESSION_KEY = "relu-session-id";
let nextId = 1;

function toSources(sql?: string | null, result?: SqlResult | null, documents?: ApiSource[] | null): Source[] {
  const list: Source[] = (Array.isArray(documents) ? documents : []).map((d) =>
    ({ kind: "document", document: d.source_id ?? "", section: d.locator, excerpt: d.snippet }));
  return sql ? [{ kind: "database", sql, columns: result?.columns, rows: result?.rows }, ...list] : list;
}

function fromStored(rows: Stored[]): Entry[] {
  return rows.flatMap((r) => [
    { id: nextId++, who: "user" as const, text: r.question },
    { id: nextId++, who: "bot" as const, text: r.answer || t.answer.empty, refused: r.refused,
      sources: toSources(r.sql, null, r.sources), messageId: r.message_id, rated: !!r.rating },
  ]);
}

/** The state shown above an answer. Most answers need none: their sources speak for them. */
function badgeOf(e: Entry) {
  if (e.error) return <StateBadge state="error" />;
  if (e.clarify) return <StateBadge state="partial" label={t.states.clarify} />;
  const only = e.sources?.length === 1 ? e.sources[0] : null;
  if (only?.kind === "database" && only.rows?.length === 0) return <StateBadge state="notFound" label={t.states.noRows} />;
  return undefined;
}

export default function Chat({ role }: { role: Role }) {
  const router = useRouter();
  // One conversation id per browser tab. The server ties it to the logged-in user, so it cannot be used by someone else.
  const [sessionId, setSessionId] = useState<string>("");
  const [entries, setEntries] = useState<Entry[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const lastQuestion = useRef<HTMLDivElement>(null);
  const lastId = entries.at(-1)?.id;
  const lastQuestionId = entries.findLast((e) => e.who === "user")?.id;

  // Show the latest question at the top, so a long answer is read from its start.
  useEffect(() => {
    lastQuestion.current?.scrollIntoView({ block: "start" });
  }, [lastId]);

  // Restore the earlier questions of this conversation after a reload. The state is set when the history request answers.
  useEffect(() => {
    let id = sessionStorage.getItem(SESSION_KEY);
    if (!id) {
      id = crypto.randomUUID();
      sessionStorage.setItem(SESSION_KEY, id);
    }
    const conversation = id;
    let stale = false;
    fetch(`/api/history?session_id=${encodeURIComponent(conversation)}`)
      .then(async (r) => {
        if (stale) return;
        if (r.status === 401) {
          router.replace("/login");
          return;
        }
        if (r.ok) setEntries(fromStored((await r.json()) as Stored[]));
        else setNotice(t.errors.history);
        setSessionId(conversation);
      })
      .catch(() => {
        if (!stale) {
          setNotice(t.errors.history);
          setSessionId(conversation);
        }
      });
    return () => {
      stale = true;
    };
  }, [router]);

  const add = (e: Omit<Entry, "id">) => {
    const entry = { ...e, id: nextId++ };
    setEntries((list) => [...list, entry]);
    return entry.id;
  };
  const patch = (id: number, change: Partial<Entry>) =>
    setEntries((list) => list.map((e) => (e.id === id ? { ...e, ...change } : e)));

  function newConversation() {
    const id = crypto.randomUUID();
    sessionStorage.setItem(SESSION_KEY, id);
    setSessionId(id);
    setEntries([]);
    setNotice(null);
  }

  async function ask(question: string) {
    if (busy || !sessionId) return;
    setNotice(null);
    add({ who: "user", text: question });
    const waiting = add({ who: "bot", text: "", waiting: true });
    setBusy(true);
    try {
      const r = await fetch("/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: question }),
      });
      setEntries((list) => list.filter((x) => x.id !== waiting));
      if (r.status === 401) {
        router.replace("/login");
        return;
      }
      const j = await r.json().catch(() => ({}));
      if (!r.ok) {
        add({ who: "bot", text: j.detail ?? t.errors.service, error: true });
        return;
      }
      add({
        who: "bot",
        text: j.answer || t.answer.empty,
        refused: !!j.refused,
        clarify: !!j.needs_clarification,
        sources: toSources(j.sql, j.sql_result, j.sources),
        messageId: j.message_id,
      });
    } catch {
      setEntries((list) => list.filter((x) => x.id !== waiting));
      add({ who: "bot", text: t.errors.network, error: true });
    } finally {
      setBusy(false);
    }
  }

  async function sendFeedback(entry: Entry, rating: 1 | -1, fix?: string) {
    if (!entry.messageId) return;
    patch(entry.id, { rated: true });
    const r = await fetch("/api/feedback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId, message_id: entry.messageId, rating,
        correction: fix ?? null,
      }),
    }).catch(() => null);
    if (!r?.ok) patch(entry.id, { rated: false });      // not saved: let the user vote again
    setNotice(r?.ok ? null : t.errors.feedback);
  }

  function reply(e: Entry) {
    if (e.waiting) return <AnswerBubble text={t.answer.waiting} className="animate-pulse text-muted motion-reduce:animate-none" />;
    const feedback = e.messageId && <Feedback done={e.rated} onSend={(rating, fix) => sendFeedback(e, rating, fix)} />;
    if (e.refused) return <><RefusalCard reason={e.text} />{feedback}</>;
    return <AnswerBubble text={e.text} sources={e.sources} badge={badgeOf(e)}>{feedback}</AnswerBubble>;
  }

  return (
    <div className="chat">
      <Nav role={role} />
      <main className="log" aria-live="polite">
        {sessionId && entries.length === 0 && (
          <div className="welcome">
            <h2>{t.welcome.title}</h2>
            <p>{t.welcome.text}</p>
            <div className="examples">
              {t.welcome.examples[role].map((q) => (
                <button key={q} type="button" onClick={() => ask(q)} disabled={busy}>{q}<ArrowIcon /></button>
              ))}
            </div>
          </div>
        )}
        {entries.map((e) => (
          <div key={e.id} ref={e.id === lastQuestionId ? lastQuestion : undefined} className="scroll-mt-3">
            {e.who === "user" ? <UserBubble text={e.text} /> : reply(e)}
          </div>
        ))}
      </main>
      <footer className="composer">
        <Composer onSend={ask} onNew={entries.length > 0 ? newConversation : undefined} busy={busy} disabled={!sessionId}
                  notice={notice && <span role="status"><StateBadge state="error" label={notice} /></span>} />
      </footer>
    </div>
  );
}
