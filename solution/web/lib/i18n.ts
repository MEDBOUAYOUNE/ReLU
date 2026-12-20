// Every French text of the chat interface. To add a language, add an object with the same shape.
import type { Role } from "@/lib/roles";

export const fr = {
  app: { name: "Assistant RH", company: "MedNumTrust" },
  nav: { dashboard: "Tableau de bord", chat: "Retour au chat", logout: "Se déconnecter", theme: "Changer de thème" },
  banner: { title: "Données synthétiques", text: "Les personnes et les chiffres affichés sont fictifs." },
  roles: {
    employee: { name: "Employé", scope: "Vos données et les règles RH" },
    manager: { name: "Manager", scope: "Vos données et celles de votre équipe" },
    hr_admin: { name: "Admin RH", scope: "Données RH et tableau de bord" },
  } satisfies Record<Role, { name: string; scope: string }>,
  login: {
    headline: "Une réponse claire, sa source, et rien d'indiscret.",
    sampleQuestion: "Combien de jours pour mon mariage ?",
    sampleAnswer: "5 jours ouvrés, sur présentation de l'acte.",
    sampleSource: "Politique Congés Absences 2026 · § 4",
    title: "Connexion", demo: "Mode démo : choisissez un profil pour entrer.", password: "Entrez votre numéro et votre mot de passe.",
    toPassword: "Utiliser un mot de passe", toDemo: "Revenir aux profils de démo",
    id: "Numéro de salarié", secret: "Mot de passe", submit: "Se connecter", busy: "Connexion…",
    idMissing: "Indiquez un numéro de salarié valide.", secretMissing: "Indiquez votre mot de passe.",
    failed: "Connexion impossible. Réessayez.",
  },
  welcome: {
    title: "Que voulez-vous savoir ?",
    text: "Je réponds à partir des politiques RH et des données RH autorisées à votre profil.",
    // The role only changes the suggestions: access rights are checked by the API.
    examples: {
      employee: ["Combien de jours de congés me reste-t-il ?", "Combien de jours de télétravail ai-je par semaine ?",
                 "Comment signaler un harcèlement ?", "Quel est le plafond pour une nuit d'hôtel à Lyon ?"],
      manager: ["Qui fait partie de mon équipe ?", "Quelle est la période d'essai d'un cadre ?",
                "Combien de jours de congés me reste-t-il ?", "Comment signaler un harcèlement ?"],
      hr_admin: ["Combien de salariés actifs par site ?", "Quel est le salaire de base moyen des cadres ?",
                 "Combien de postes sont ouverts par département ?", "Quelle est la période d'essai d'un cadre ?"],
    } satisfies Record<Role, string[]>,
  },
  composer: {
    label: "Votre question", placeholder: "Posez votre question RH, en français ou en anglais…", send: "Envoyer",
    hint: "Cliquez sur une source pour vérifier une réponse.", newConversation: "Nouvelle conversation",
  },
  answer: { waiting: "Recherche en cours…", empty: "(pas de réponse)" },
  states: {
    ok: "Réponse avec source", partial: "Réponse partielle", notFound: "Information introuvable", error: "Erreur du service",
    clarify: "Précision demandée", noRows: "Aucune donnée trouvée",
  },
  refusal: { title: "Je ne peux pas vous aider sur ce point", contact: "Contacter l'équipe RH" },
  source: {
    label: "Source :", database: "base RH", noExcerpt: "Extrait non disponible.", document: "Document", section: "Section",
    tables: "Tables lues", rowsTitle: "Lignes de la base", rowsGone: "Les lignes ne sont pas conservées. Reposez la question pour les revoir.",
    query: "Requête exécutée, en lecture seule et avec vos droits", close: "Fermer",
    rows: (n: number) => `${n} ligne${n > 1 ? "s" : ""}`,
    firstRows: (n: number) => `Seules les ${n} premières lignes sont affichées.`,
    tableNames: {
      employees: "salariés", salaries: "salaires", current_salaries: "salaires", salary_grid: "grille salariale",
      leave_requests: "demandes de congé", leave_balances: "soldes de congés", leave_types: "types de congé",
      trainings: "formations", training_enrollments: "inscriptions aux formations", performance_reviews: "évaluations",
      job_postings: "offres d'emploi", applications: "candidatures", sites: "sites", departments: "départements",
      job_positions: "postes",
    } as Record<string, string>,
  },
  feedback: {
    up: "Réponse utile", down: "Réponse fausse ou incomplète", thanks: "Merci pour votre retour",
    title: "Corriger cette réponse", text: "Votre correction aide l'assistant à mieux comprendre vos termes.",
    label: "Quelle est la bonne réponse ? (facultatif)", cancel: "Annuler", send: "Envoyer",
  },
  errors: {
    service: "Le service ne répond pas. Réessayez plus tard.",
    network: "Le service ne répond pas. Vérifiez votre connexion et réessayez.",
    history: "L'historique n'a pas pu être chargé.", feedback: "Le retour n'a pas pu être envoyé.",
  },
};

export const t = fr;
