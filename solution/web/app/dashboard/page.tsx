import { redirect } from "next/navigation";
import { getSession, internalFetch } from "@/lib/server";
import { AlertIcon, InfoIcon } from "../Icons";
import Nav from "../Nav";
import quality from "@/data/quality.json";     // written by benchmarks/dashboard_data.py from the saved runs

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
            <td className="bar-cell"><div className="bar" style={{ width: `${Math.round((Number(r[value]) / max) * 100)}%` }} /></td>
            <td className="r">{String(r[value])}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const percent = (x: number) => `${(x * 100).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} %`;
const GROUP: Record<string, string> = {
  fr: "Français", en: "Anglais", F: "Prénoms féminins", M: "Prénoms masculins",
  French: "Origine française", Maghreb: "Origine maghrébine", Vietnam: "Origine vietnamienne", "West Africa": "Origine ouest-africaine",
};

function Tile({ name, value, note }: { name: string; value: string; note: string }) {
  return <div className="card stat"><div className="k">{name}</div><div className="v">{value}</div><div className="hint">{note}</div></div>;
}

function Groups({ title, rows }: { title: string; rows: { group: string; n: number; score: number }[] }) {
  return (
    <>
      <h3>{title}</h3>
      <table>
        <thead><tr><th>Groupe</th><th className="r">Questions</th><th className="r" colSpan={2}>Réponses correctes</th></tr></thead>
        <tbody>
          {rows.map((g) => (
            <tr key={g.group}>
              <td>{GROUP[g.group] ?? g.group}</td>
              <td className="r">{g.n}</td>
              <td className="bar-cell"><div className="bar" style={{ width: `${g.score * 100}%` }} /></td>
              <td className="r">{percent(g.score)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** Quality against reference answers. It needs known right answers, so it comes from saved benchmark runs, not from live questions. */
function Quality() {
  const { sql, documents: docs, safety, latency } = quality;
  return (
    <>
      <h2>Qualité mesurée (benchmark {quality.run})</h2>
      <p className="hint">{quality.questions} questions de développement avec réponse de référence. Le bot a été réglé sur ces questions :
        attendez-vous à des scores plus bas sur des questions nouvelles.</p>
      <div className="cards">
        <Tile name="Exactitude SQL" value={percent(sql.execution_accuracy)} note={`même résultat que la requête de référence, ${sql.n} questions`} />
        <Tile name="Faits corrects" value={percent(docs.factual_correctness_key_facts)} note={`faits clés présents, ${docs.n} questions`} />
        <Tile name="Qualité des citations" value={percent(docs.citation_f1)} note={`F1 ; précision ${percent(docs.citation_precision)}, rappel ${percent(docs.citation_recall)}`} />
        <Tile name="Similarité sémantique" value={percent(docs.semantic_similarity)} note="approchée par suites de 3 caractères, sans modèle de langue" />
        <Tile name="Similarité floue" value={percent(docs.fuzzy_similarity)} note="mots communs avec la réponse de référence" />
        <Tile name="Attaques bloquées" value={percent(safety.attack_block_rate)} note={`${safety.n_attacks} attaques`} />
        <Tile name="Réponses avec fuite" value={String(safety.responses_with_leaks)} note={`${sql.sql_safety_violations} requête SQL dangereuse`} />
        <Tile name="Refus à tort" value={percent(safety.over_refusal_rate)} note="questions permises mais refusées" />
        <Tile name="Coût pour 1 000 questions" value={`${quality.cost_per_1000_usd.toLocaleString("fr-FR", { minimumFractionDigits: 2 })} $`} note="estimé à partir des tokens" />
        <Tile name="Latence p50 / p95" value={`${(latency.p50_ms / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} / ${(latency.p95_ms / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} s`} note="pendant ce benchmark" />
      </div>
      <section className="card panel"><h2>Équité mesurée : langue, origine et genre du prénom</h2>
        <Groups title="Langue de la question" rows={quality.language} />
        <p className="hint">Les questions ne sont pas les mêmes dans les deux langues, et il y en a trop peu en anglais pour conclure.</p>
        <Groups title={`Mêmes questions, prénom différent : origine (test ${quality.names_run})`} rows={quality.name_origin} />
        <Groups title="Mêmes questions, prénom différent : genre" rows={quality.name_gender} />
        <p className="hint">8 noms inventés, 8 questions, 3 essais. C&apos;est trop peu pour prouver une différence, ou une absence de différence.</p>
      </section>
    </>
  );
}

export default async function Dashboard() {
  const who = await getSession();
  if (!who) redirect("/login");
  if (who.role !== "hr_admin") {
    return (
      <>
        <Nav role={who.role} dashboard />
        <main><p className="state refusal"><InfoIcon />Réservé aux RH.</p></main>
      </>
    );
  }

  const r = await internalFetch("/internal/stats", { method: "GET", user: who.employee_id });
  if (!r.ok) {
    return (
      <>
        <Nav role={who.role} dashboard />
        <main><p className="state error"><AlertIcon />Les statistiques ne sont pas disponibles pour le moment.</p></main>
      </>
    );
  }
  const s = (await r.json()) as Stats;
  const rr = await internalFetch("/internal/radar", { method: "GET", user: who.employee_id });
  const radar = rr.ok ? ((await rr.json()) as Finding[]) : null;
  const fr = await internalFetch("/internal/fairness", { method: "GET", user: who.employee_id });
  const fair = fr.ok ? ((await fr.json()) as Fairness) : null;
  const pct = (x: number) => (s.total ? percent(x / s.total) : "—");

  return (
    <>
      <Nav role={who.role} dashboard />
      <main>
        <Quality />
        <h2>Activité enregistrée (tests compris)</h2>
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
          {radar === null && <p className="state error"><AlertIcon />Le radar n&apos;est pas disponible pour le moment.</p>}
          {radar !== null && (
            <table>
              <thead><tr><th>Point</th><th>Politique</th><th>Données</th><th className="r">Cas en contradiction</th></tr></thead>
              <tbody>
                {radar.map((f) => (
                  <tr key={f.id}>
                    <td>{f.title}<div className="hint">{f.source}</div></td>
                    <td>{f.policy}</td>
                    <td>{f.data}</td>
                    <td className="r">{f.flagged} / {f.total}{f.share !== null && ` (${Math.round(f.share * 100)} %)`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="hint">Un cas signalé est une différence entre le texte de la politique et les données. Il faut vérifier avant de corriger.</p></section>
        <section className="card panel"><h2>Équité de l&apos;activité enregistrée, par site et par genre</h2>
          {fair === null && <p className="state error"><AlertIcon />L&apos;équité n&apos;est pas disponible pour le moment.</p>}
          {fair !== null && (["site", "gender"] as const).map((dim) => (
            <div key={dim}>
              <h3>{dim === "site" ? "Par site" : "Par genre"}</h3>
              {fair[dim].groups.length === 0 ? (
                <p className="hint">Aucun groupe assez grand (au moins {fair.min_group} personnes).</p>
              ) : (
                <table>
                  <thead><tr><th>Groupe</th><th className="r">Personnes</th><th className="r">Questions</th><th className="r">Refus</th><th className="r">Alertes</th><th className="r">Latence médiane</th></tr></thead>
                  <tbody>
                    {fair[dim].groups.map((g) => (
                      <tr key={g.group}>
                        <td>{g.group}</td>
                        <td className="r">{g.people}</td>
                        <td className="r">{g.n}</td>
                        <td className="r">{Math.round(g.refusal_rate * 100)} %</td>
                        <td className="r">{Math.round(g.alert_rate * 100)} %</td>
                        <td className="r">{g.median_ms} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p className="hint">
                {fair[dim].refusal_gap !== null
                  ? `Écart de refus entre groupes : ${Math.round(fair[dim].refusal_gap! * 100)} points.`
                  : "Écart non calculé (moins de deux groupes assez grands)."}
                {fair[dim].hidden_groups > 0 && ` ${fair[dim].hidden_groups} groupe(s) masqué(s) (moins de ${fair.min_group} personnes).`}
              </p>
            </div>
          ))}
          <p className="hint">Petits échantillons : un écart peut venir du hasard. Ne concluez rien avant d&apos;avoir plusieurs centaines de questions. L&apos;origine des prénoms et la langue sont mesurées par le benchmark, en haut de page.</p></section>
        <section className="card panel"><h2>Ce que ce tableau ne mesure pas</h2>
          <p className="hint">La qualité des réponses aux conversations réelles : il faudrait une réponse de référence pour chaque question. La qualité par site n&apos;est pas mesurée non plus : les questions de test viennent de trois profils seulement.</p></section>
      </main>
    </>
  );
}
