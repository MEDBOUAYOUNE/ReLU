"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertIcon, InfoIcon, SourceIcon } from "./Icons";
import Nav from "./Nav";

type Source = { source_id?: string; locator?: string; snippet?: string };
type Cell = string | number | boolean | null;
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
  sql?: string | null;
  result?: SqlResult | null;
  messageId?: string;
  feedback?: "up" | "down" | "asking";
};
type Stored = { message_id: string; question: string; answer: string; refused: boolean; sources: Source[];
                sql: string | null; rating: number | null };

const SESSION_KEY = "relu-session-id";
const MAX_ROWS = 50;

// Shown on the empty screen. The role only changes the suggestions: access rights are checked by the API.
const EXAMPLES: Record<string, string[]> = {
  employee: ["Combien de jours de congés me reste-t-il ?", "Combien de jours de télétravail ai-je par semaine ?",
             "Comment signaler un harcèlement ?", "Quel est le plafond pour une nuit d'hôtel à Lyon ?"],
  manager: ["Qui fait partie de mon équipe ?", "Quelle est la période d'essai d'un cadre ?",
            "Combien de jours de congés me reste-t-il ?", "Comment signaler un harcèlement ?"],
  hr_admin: ["Combien de salariés actifs par site ?", "Quel est le salaire de base moyen des cadres ?",
             "Combien de postes sont ouverts par département ?", "Quelle est la période d'essai d'un cadre ?"],
};
let nextId = 1;

function fromStored(rows: Stored[]): Entry[] {
  return rows.flatMap((r) => [
    { id: nextId++, who: "user" as const, text: r.question },
    { id: nextId++, who: "bot" as const, text: r.answer || "(pas de réponse)", refused: r.refused,
      sources: r.sources ?? [], sql: r.sql, messageId: r.message_id,
      feedback: r.rating ? (r.rating > 0 ? "up" as const : "down" as const) : undefined },
  ]);
}

function cell(v: Cell) {
  return v === null ? "—" : typeof v === "number" ? v.toLocaleString("fr-FR", { useGrouping: false }) : String(v);
}

/** Where a figure comes from: the rows returned by the database and the query that was run. */
function Data({ sql, result }: { sql: string; result?: SqlResult | null }) {
  const rows = result?.rows ?? [];
  return (
    <details className="source data">
      <summary><SourceIcon /><span>Source : base RH{result && ` — ${rows.length} ligne${rows.length > 1 ? "s" : ""}`}</span><span className="chevron" /></summary>
      <div className="source-body">
        {!result && <p>Les lignes ne sont pas conservées. Reposez la question pour les revoir.</p>}
        {result && rows.length > 0 && (
          <div className="scroll">
            <table>
              <thead><tr>{result.columns.map((c, i) => <th key={i} className={typeof rows[0][i] === "number" ? "r" : undefined}>{c}</th>)}</tr></thead>
              <tbody>
                {rows.slice(0, MAX_ROWS).map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "r" : undefined}>{cell(v)}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
        )}
        {rows.length > MAX_ROWS && <p>Seules les {MAX_ROWS} premières lignes sont affichées.</p>}
        <p>Requête exécutée, en lecture seule et avec vos droits :</p>
        <pre>{sql}</pre>
      </div>
    </details>
  );
}

export default function Chat({ role }: { role: string }) {
  const router = useRouter();
  // One conversation id per browser tab. The server ties it to the logged-in user, so it cannot be used by someone else.
  const [sessionId, setSessionId] = useState<string>("");
  const [entries, setEntries] = useState<Entry[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [correction, setCorrection] = useState<Record<number, string>>({});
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
        else setNotice("L'historique n'a pas pu être chargé.");
        setSessionId(conversation);
      })
      .catch(() => {
        if (!stale) {
          setNotice("L'historique n'a pas pu être chargé.");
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
    setCorrection({});
    setNotice(null);
  }

  async function ask(question: string) {
    if (!question || busy || !sessionId) return;
    setText("");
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
        add({ who: "bot", text: j.detail ?? "Le service ne répond pas. Réessayez plus tard.", error: true });
        return;
      }
      add({
        who: "bot",
        text: j.answer || "(pas de réponse)",
        refused: !!j.refused,
        clarify: !!j.needs_clarification,
        sources: Array.isArray(j.sources) ? j.sources : [],
        sql: j.sql,
        result: j.sql_result,
        messageId: j.message_id,
      });
    } catch {
      setEntries((list) => list.filter((x) => x.id !== waiting));
      add({ who: "bot", text: "Le service ne répond pas. Vérifiez votre connexion et réessayez.", error: true });
    } finally {
      setBusy(false);
    }
  }

  async function sendFeedback(entry: Entry, rating: 1 | -1, fix?: string) {
    if (!entry.messageId) return;
    patch(entry.id, { feedback: rating > 0 ? "up" : "down" });
    const r = await fetch("/api/feedback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId, message_id: entry.messageId, rating,
        correction: fix ? fix : null,
      }),
    }).catch(() => null);
    if (!r?.ok) patch(entry.id, { feedback: undefined });      // not saved: let the user vote again
    setNotice(r?.ok ? null : "Le retour n'a pas pu être envoyé.");
  }

  return (
    <div className="chat">
      <Nav role={role} />
        <main className="log" aria-live="polite">
          {sessionId && entries.length === 0 && (
            <div className="welcome">
              <h2>Que voulez-vous savoir ?</h2>
              <p>Je réponds à partir des politiques RH et des données RH autorisées à votre profil.</p>
              <div className="examples">
                {(EXAMPLES[role] ?? EXAMPLES.employee).map((q) => (
                  <button key={q} type="button" onClick={() => ask(q)} disabled={busy}>{q}</button>
                ))}
              </div>
            </div>
          )}
          {entries.map((e) => (
            <div key={e.id} ref={e.id === lastQuestionId ? lastQuestion : undefined}
                 className={`msg ${e.who}${e.error ? " error" : ""}${e.refused ? " refused" : ""}`}>
              {e.waiting && <span className="waiting">Recherche en cours…</span>}
              {e.refused && <div className="msg-title"><InfoIcon />Je ne peux pas vous aider sur ce point</div>}
              {e.error && <div className="msg-title"><AlertIcon />Erreur</div>}
              {e.clarify && <span className="tag">Précision demandée</span>}
              {/* React escapes this text. Never use dangerouslySetInnerHTML for answers. */}
              <div className="text">{e.text}</div>
              {(e.sql || (e.sources && e.sources.length > 0)) && (
                <div className="sources">
                  {e.sql && <Data sql={e.sql} result={e.result} />}
                  {e.sources?.map((s, i) => (
                    <details key={i} className="source">
                      <summary><SourceIcon /><span>Source : {[s.source_id, s.locator].filter(Boolean).join(" — ")}</span><span className="chevron" /></summary>
                      <div className="source-body"><p>{s.snippet || "Extrait non disponible."}</p></div>
                    </details>
                  ))}
                </div>
              )}
              {e.who === "bot" && e.messageId && !e.error && (
                <div className="feedback">
                  {e.feedback === "up" || e.feedback === "down" ? (
                    <span>{e.feedback === "up" ? "👍" : "👎"} Merci pour votre retour.</span>
                  ) : e.feedback === "asking" ? (
                    <>
                      <textarea rows={2} maxLength={2000} placeholder="Quelle est la bonne réponse ? (facultatif)"
                                aria-label="Correction" value={correction[e.id] ?? ""}
                                onChange={(ev) => setCorrection({ ...correction, [e.id]: ev.target.value })} />
                      <div>
                        <button className="btn small" type="button"
                                onClick={() => sendFeedback(e, -1, (correction[e.id] ?? "").trim())}>Envoyer</button>
                      </div>
                    </>
                  ) : (
                    <div>
                      <button className="btn small" type="button" aria-label="Réponse utile"
                              onClick={() => sendFeedback(e, 1)}>👍</button>{" "}
                      <button className="btn small" type="button" aria-label="Réponse fausse ou incomplète"
                              onClick={() => patch(e.id, { feedback: "asking" })}>👎</button>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
      </main>
      <footer className="composer">
        {notice && <p className="state error" role="status"><AlertIcon />{notice}</p>}
        <form className="ask" onSubmit={(e) => { e.preventDefault(); ask(text.trim()); }}>
          <input aria-label="Votre question" placeholder="Posez votre question RH…" maxLength={4000}
                 value={text} onChange={(ev) => setText(ev.target.value)} autoComplete="off" required disabled={!sessionId} />
          <button className="btn" type="submit" disabled={busy || !sessionId}>Envoyer</button>
        </form>
        <p className="hint">
          Cliquez sur une source pour vérifier une réponse. 👎 permet de la corriger.
          <button className="link" type="button" onClick={newConversation} disabled={busy || entries.length === 0}>Nouvelle conversation</button>
        </p>
      </footer>
    </div>
  );
}
