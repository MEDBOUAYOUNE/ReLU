"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "./Nav";

type Source = { source_id?: string; locator?: string };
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

let nextId = 1;

export default function Chat({ role }: { role: string }) {
  const router = useRouter();
  // One conversation id per page load. The server ties it to the logged-in user.
  const sessionId = useRef<string>(crypto.randomUUID());
  const [entries, setEntries] = useState<Entry[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [correction, setCorrection] = useState<Record<number, string>>({});

  const add = (e: Omit<Entry, "id">) => {
    const entry = { ...e, id: nextId++ };
    setEntries((list) => [...list, entry]);
    return entry.id;
  };
  const patch = (id: number, change: Partial<Entry>) =>
    setEntries((list) => list.map((e) => (e.id === id ? { ...e, ...change } : e)));

  async function ask(e: React.FormEvent) {
    e.preventDefault();
    const question = text.trim();
    if (!question || busy) return;
    setText("");
    setNotice(null);
    add({ who: "user", text: question });
    const waiting = add({ who: "bot", text: "…" });
    setBusy(true);
    try {
      const r = await fetch("/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId.current, message: question }),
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
        session_id: sessionId.current, message_id: entry.messageId, rating,
        correction: fix ? fix : null,
      }),
    });
    setNotice(r.ok ? "Merci pour votre retour." : "Le retour n'a pas pu être envoyé.");
  }

  return (
    <>
      <Nav role={role} />
      <main>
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
                  Sources : {e.sources.map((s) => [s.source_id, s.locator].filter(Boolean).join(" — ")).join(" ; ")}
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
                 value={text} onChange={(ev) => setText(ev.target.value)} autoComplete="off" required />
          <button className="btn" type="submit" disabled={busy}>Envoyer</button>
        </form>
        <p className="hint">Les réponses viennent des politiques RH et de la base RH autorisée à votre profil. 👍 / 👎 permettent de corriger une réponse.</p>
      </main>
    </>
  );
}
