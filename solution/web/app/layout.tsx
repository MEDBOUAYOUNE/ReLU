import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

// Fonts are served by the app itself: no outside request, and nothing to download during the build.
const inter = localFont({ src: "./fonts/inter-latin.woff2", weight: "100 900", variable: "--font-inter" });
const spaceGrotesk = localFont({ src: "./fonts/space-grotesk-latin.woff2", weight: "300 700", variable: "--font-space-grotesk" });

export const metadata: Metadata = {
  title: "Assistant RH MedNumTrust",
  description: "Assistant RH : réponses tirées des politiques et de la base RH autorisée.",
  icons: {
    icon: [{ url: "/favicon.svg", type: "image/svg+xml" }, { url: "/favicon-32.png", type: "image/png", sizes: "32x32" }],
    apple: "/apple-touch-icon.png",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={`${inter.variable} ${spaceGrotesk.variable}`}>
      <body>{children}</body>
    </html>
  );
}
