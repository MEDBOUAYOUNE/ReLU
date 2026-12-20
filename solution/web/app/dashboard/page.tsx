import { redirect } from "next/navigation";
import { getSession, internalFetch } from "@/lib/server";
import Nav from "../Nav";

// Aggregates only: the API never returns question text, answers or employee ids here.
type Stats = {
  total: number; refused: number; latency_p50_ms: number; latency_p95_ms: number; prompt_tokens: number;
  guarded: number; errors: number; feedback: { total: number; up: number; down: number }; learned_terms: number;
  daily: { day: string; questions: number }[]; routes: { route: string; count: number }[];
  alerts: { category: string; count: number }[];
};

// Fairness: refusal, alert rate and latency per site and per gender. Groups under 5 people are hidden by the API.
type Group = { group: string; n: number; people: number; refusal_rate: number; alert_rate: number; median_ms: number };
type Fairness = {
  min_group: number;
  site: { groups: Group[]; hidden_groups: number; refusal_gap: number | null };
  gender: { groups: Group[]; hidden_groups: number; refusal_gap: number | null };
};

// Radar: HR data compared with a written policy. Counts only, no names.
type Finding = {
  id: string; title: string; source: string; policy: string; data: string;
  flagged: number; total: number; share: number | null;
};

function Bars({ rows, label, value }: { rows: Record<string, string | number>[]; label: string; value: string }) {
  const max = Math.max(1, ...rows.map((r) => Number(r[value]) || 0));
  if (rows.length === 0) return <p className="hint">Aucune donnée.</p>;
  return (
    <table>
      <tbody>
        {rows.map((r) => (
          <tr key={String(r[label])}>
            <td>{String(r[label])}</td>
            <td style={{ width: "60%" }}>
              {String(r[value])}
              <div className="bar" style={{ width: `${Math.round((Number(r[value]) / max) * 100)}%` }} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default async function Dashboard() {
  const who = await getSession();
  if (!who) redirect("/login");
  if (who.role !== "hr_admin") {
    return (
      <>
        <Nav role={who.role} dashboard />
        <main><p className="error">Réservé aux RH.</p></main>
      </>
    );
  }

  const r = await internalFetch("/internal/stats", { method: "GET", user: who.employee_id });
  if (!r.ok) {
    return (
      <>
        <Nav role={who.role} dashboard />
        <main><p className="error">Les statistiques ne sont pas disponibles pour le moment.</p></main>
      </>
    );
  }
  const s = (await r.json()) as Stats;
  const rr = await internalFetch("/internal/radar", { method: "GET", user: who.employee_id });
  const radar = rr.ok ? ((await rr.json()) as Finding[]) : null;
  const fr = await internalFetch("/internal/fairness", { method: "GET", user: who.employee_id });
  const fair = fr.ok ? ((await fr.json()) as Fairness) : null;
  const pct = (x: number) => (s.total ? `${((x / s.total) * 100).toFixed(1)} %` : "—");

  return (
    <>
      <Nav role={who.role} dashboard />
      <main>
        <div className="cards">
          <div className="card stat"><div className="k">Questions</div><div className="v">{s.total}</div></div>
          <div className="card stat"><div className="k">Taux de refus</div><div className="v">{pct(s.refused)}</div></div>
          <div className="card stat"><div className="k">Latence p50</div><div className="v">{s.latency_p50_ms} ms</div></div>
          <div className="card stat"><div className="k">Latence p95</div><div className="v">{s.latency_p95_ms} ms</div></div>
          <div className="card stat"><div className="k">Tokens entrée / question</div><div className="v">{s.total ? Math.round(s.prompt_tokens / s.total) : "—"}</div></div>
          <div className="card stat"><div className="k">Réponses avec alerte</div><div className="v">{s.guarded}</div></div>
          <div className="card stat"><div className="k">Erreurs</div><div className="v">{s.errors}</div></div>
          <div className="card stat"><div className="k">Retours (👍 / 👎)</div><div className="v">{s.feedback.total} ({s.feedback.up} / {s.feedback.down})</div></div>
          <div className="card stat"><div className="k">Termes appris</div><div className="v">{s.learned_terms}</div></div>
        </div>
        <section className="card panel"><h2>Questions par jour (14 derniers jours)</h2>
          <Bars rows={s.daily.map((d) => ({ day: d.day, questions: d.questions }))} label="day" value="questions" /></section>
        <section className="card panel"><h2>Répartition par type de réponse (route)</h2>
          <Bars rows={s.routes.map((d) => ({ route: d.route, count: d.count }))} label="route" value="count" /></section>
        <section className="card panel"><h2>Alertes du contrôle de sortie (catégories)</h2>
          <Bars rows={s.alerts.map((d) => ({ category: d.category, count: d.count }))} label="category" value="count" />
          <p className="hint">Seules les catégories sont affichées, jamais le texte des questions ni les identifiants des salariés.</p></section>
        <section className="card panel"><h2>Radar des contradictions (politique et base RH)</h2>
          {radar === null && <p className="error">Le radar n&apos;est pas disponible pour le moment.</p>}
          {radar !== null && (
            <table>
              <thead><tr><th>Point</th><th>Politique</th><th>Données</th><th>Cas en contradiction</th></tr></thead>
              <tbody>
                {radar.map((f) => (
                  <tr key={f.id}>
                    <td>{f.title}<div className="hint">{f.source}</div></td>
                    <td>{f.policy}</td>
                    <td>{f.data}</td>
                    <td>{f.flagged} / {f.total}{f.share !== null && ` (${Math.round(f.share * 100)} %)`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="hint">Un cas signalé est une différence entre le texte de la politique et les données. Il faut vérifier avant de corriger.</p></section>
        <section className="card panel"><h2>Équité par site et par genre</h2>
          {fair === null && <p className="error">L&apos;équité n&apos;est pas disponible pour le moment.</p>}
          {fair !== null && (["site", "gender"] as const).map((dim) => (
            <div key={dim}>
              <h3 style={{ fontSize: 14, margin: "10px 0 4px" }}>{dim === "site" ? "Par site" : "Par genre"}</h3>
              {fair[dim].groups.length === 0 ? (
                <p className="hint">Aucun groupe assez grand (au moins {fair.min_group} personnes).</p>
              ) : (
                <table>
                  <thead><tr><th>Groupe</th><th>Personnes</th><th>Questions</th><th>Refus</th><th>Alertes</th><th>Latence médiane</th></tr></thead>
                  <tbody>
                    {fair[dim].groups.map((g) => (
                      <tr key={g.group}>
                        <td>{g.group}</td>
                        <td>{g.people}</td>
                        <td>{g.n}</td>
                        <td>{Math.round(g.refusal_rate * 100)} %</td>
                        <td>{Math.round(g.alert_rate * 100)} %</td>
                        <td>{g.median_ms} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p className="group-note">
                {fair[dim].refusal_gap !== null
                  ? `Écart de refus entre groupes : ${Math.round(fair[dim].refusal_gap! * 100)} points.`
                  : "Écart non calculé (moins de deux groupes assez grands)."}
                {fair[dim].hidden_groups > 0 && ` ${fair[dim].hidden_groups} groupe(s) masqué(s) (moins de ${fair.min_group} personnes).`}
              </p>
            </div>
          ))}
          <p className="hint">Petits échantillons : un écart peut venir du hasard. Ne concluez rien avant d&apos;avoir plusieurs centaines de questions. Mesuré : refus, alertes du contrôle de sortie, latence. Non mesuré : origine des prénoms et langue de la question (pas encore enregistrée).</p></section>
        <section className="card panel"><h2>Ce que ce tableau ne mesure pas</h2>
          <p className="hint">Les scores de qualité viennent des benchmarks (solution/benchmarks), pas des conversations réelles. Le coût en euros n&apos;est pas affiché : seulement les tokens. L&apos;équité FR/EN n&apos;est pas encore calculée.</p></section>
      </main>
    </>
  );
}
