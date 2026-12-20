import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// Our text sizes must be declared, otherwise "text-small text-muted" looks like two colours and one is dropped.
const merge = extendTailwindMerge({ extend: { theme: { text: ["label", "small", "body", "h2", "h1"] } } });

export function cn(...inputs: ClassValue[]) {
  return merge(clsx(inputs));
}
