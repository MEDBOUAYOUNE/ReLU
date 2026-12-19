import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Assistant RH MedNumTrust",
  description: "Assistant RH : réponses tirées des politiques et de la base RH autorisée.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}
