"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "./Nav";

type Source = { source_id?: string; locator?: string; snippet?: string };
type Entry = {
  id: number;
  who: "user" | "bot";
  text: string;
  error?: boolean;
  refused?: boolean;
  clarify?: boolean;
  sources?: Source[];
  messageId?: string;
  feedback?: "sent" | "asking";
};
type Stored = { message_id: string; question: string; answer: string; refused: boolean; sources: Source[] };

const SESSION_KEY = "relu-session-id";
let nextId = 1;

function fromStored(rows: Stored[]): Entry[] {
  return rows.flatMap((r) => [
    { id: nextId++, who: "user" as const, text: r.question },
    { id: nextId++, who: "bot" as const, text: r.answer || "(pas de réponse)", refused: r.refused,
      sources: r.sources ?? [], messageId: r.message_id },
  ]);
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

  async function ask(e: React.FormEvent) {
    e.preventDefault();
    const question = text.trim();
    if (!question || busy || !sessionId) return;
    setText("");
    setNotice(null);
    add({ who: "user", text: question });
    const waiting = add({ who: "bot", text: "…" });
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
    patch(entry.id, { feedback: "sent" });
    const r = await fetch("/api/feedback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId, message_id: entry.messageId, rating,
        correction: fix ? fix : null,
      }),
    });
    setNotice(r.ok ? "Merci pour votre retour." : "Le retour n'a pas pu être envoyé.");
  }

  return (
    <>
      <Nav role={role} />
      <main>
        <div className="toolbar">
          <button className="btn small" type="button" onClick={newConversation} disabled={busy}>Nouvelle conversation</button>
        </div>
        <div className="log" aria-live="polite">
          {entries.length === 0 && (
            <p className="hint">Posez une question sur les politiques RH ou sur les données RH autorisées à votre profil.</p>
          )}
          {entries.map((e) => (
            <div key={e.id} className={`msg ${e.who}${e.error ? " error" : ""}`}>
              {e.refused && <span className="tag refused">refusé</span>}
              {e.clarify && <span className="tag">précision demandée</span>}
              {/* React escapes this text. Never use dangerouslySetInnerHTML for answers. */}
              {e.text}
              {e.sources && e.sources.length > 0 && (
                <div className="sources">
                  <span>Sources :</span>
                  {e.sources.map((s, i) => (
                    <details key={i} className="source">
                      <summary>{[s.source_id, s.locator].filter(Boolean).join(" — ")}</summary>
                      <p>{s.snippet || "Extrait non disponible."}</p>
                    </details>
                  ))}
                </div>
              )}
              {e.who === "bot" && e.messageId && !e.error && (
                <div className="feedback">
                  {e.feedback === "sent" ? (
                    <span>Merci pour votre retour.</span>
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
        </div>
        {notice && <p className="hint" role="status">{notice}</p>}
        <form className="ask" onSubmit={ask}>
          <input aria-label="Votre question" placeholder="Posez votre question RH…" maxLength={4000}
                 value={text} onChange={(ev) => setText(ev.target.value)} autoComplete="off" required disabled={!sessionId} />
          <button className="btn" type="submit" disabled={busy || !sessionId}>Envoyer</button>
        </form>
        <p className="hint">Les réponses viennent des politiques RH et de la base RH autorisée à votre profil. Cliquez sur une source pour voir l&apos;extrait. 👍 / 👎 permettent de corriger une réponse.</p>
      </main>
    </>
  );
}
