import type { Role } from "@/lib/roles";

// The three demo accounts, created by db/setup.py. Used by the login page and by the login route.
export const DEMO_PROFILES: { id: number; role: Role }[] = [
  { id: 35, role: "employee" },
  { id: 25, role: "manager" },
  { id: 13, role: "hr_admin" },
];
