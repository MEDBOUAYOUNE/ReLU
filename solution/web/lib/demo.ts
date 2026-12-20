// The three demo accounts, created by db/setup.py. Used by the login page and by the login route.
export const DEMO_PROFILES = [
  { id: 35, title: "Salarié", sees: "Ses propres données et les règles RH" },
  { id: 25, title: "Manager", sees: "Ses données et celles de son équipe" },
  { id: 13, title: "RH", sees: "Les données RH et le tableau de bord" },
] as const;
