// Shapes from the brand kit. Each icon sits next to words, so screen readers skip it.

export function Symbol({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <path fill="var(--brand)" d="M7 0h18a7 7 0 0 1 7 7v18a7 7 0 0 1-7 7H7a7 7 0 0 1-7-7V7a7 7 0 0 1 7-7Z" />
      <path fill="var(--on-brand)" d="M7.7 7.7H12v2.6h-1.7v11.4H12v2.6H7.7ZM24.3 7.7H20v2.6h1.7v11.4H20v2.6h4.3ZM13 16a3 3 0 1 0 6 0a3 3 0 1 0-6 0Z" />
    </svg>
  );
}

export function SourceIcon() {
  return (
    <svg className="icon" width="14" height="14" viewBox="0 0 16 16" aria-hidden="true">
      <path fill="none" stroke="currentColor" strokeWidth="1.5" d="M5 2.5H3v11h2M11 2.5h2v11h-2" />
      <circle cx="8" cy="8" r="1.6" fill="currentColor" />
    </svg>
  );
}

export function InfoIcon({ size = 18 }: { size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 20 20" aria-hidden="true">
      <circle cx="10" cy="10" r="8.2" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M10 9v5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="10" cy="6.2" r="1.1" fill="currentColor" />
    </svg>
  );
}

export function AlertIcon() {
  return (
    <svg className="icon" width="18" height="18" viewBox="0 0 20 20" aria-hidden="true">
      <path d="M10 2.5 18.2 17H1.8Z" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M10 8v4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="10" cy="14.4" r="1" fill="currentColor" />
    </svg>
  );
}

export function CheckIcon() {
  return (
    <svg className="icon" width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="m4 10.5 4 4 8-9" />
    </svg>
  );
}

export function PartialIcon() {
  return (
    <svg className="icon" width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="10" cy="10" r="7.5" />
      <path d="M10 2.5a7.5 7.5 0 0 1 0 15Z" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function SearchIcon() {
  return (
    <svg className="icon" width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="8.5" cy="8.5" r="5.5" />
      <path d="m13 13 4.5 4.5" />
    </svg>
  );
}

export function ThemeIcon() {
  return (
    <svg className="icon" width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M16.5 12.2A7 7 0 0 1 7.8 3.5a7 7 0 1 0 8.7 8.7Z" />
    </svg>
  );
}

export function ThumbIcon({ down }: { down?: boolean }) {
  return (
    <svg className="icon" transform={down ? "rotate(180)" : undefined} width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M6.5 9v7.5H3V9Zm0 0 3.2-6.5c1.3 0 2.2 1 2 2.3L11.2 8h4.4c1 0 1.7.9 1.5 1.9l-1.1 5.2c-.2.8-.9 1.4-1.7 1.4H6.5" />
    </svg>
  );
}

const ROLE_PATHS = {
  employee: "M10 9.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM3.5 17.5c.4-3.4 3-5.3 6.5-5.3s6.100 1.900 6.500 5.300",
  manager: "M7 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM1.800 16.800c.3-3 2.300-4.800 5.200-4.800s4.900 1.800 5.200 4.800M13 3.300a3 3 0 0 1 0 5.400M14.800 12.400c2 .6 3.200 2.200 3.400 4.400",
  hr_admin: "M10 2.200 16.500 4.600v4.900c0 4-2.600 6.900-6.500 8.300-3.900-1.400-6.500-4.300-6.500-8.300V4.600ZM7.200 10l2 2 3.600-4",
} as const;

export function RoleIcon({ role }: { role: keyof typeof ROLE_PATHS }) {
  return (
    <svg className="icon" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={ROLE_PATHS[role]} />
    </svg>
  );
}

export function ArrowIcon() {
  return (
    <svg className="icon" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 10h12M11 5l5 5-5 5" />
    </svg>
  );
}
