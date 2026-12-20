import type { Metadata } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import { ThemeProvider } from "@/components/ThemeProvider";
import "./globals.css";

// Downloaded once during the build, then served by the app itself: the browser never calls Google.
const inter = Inter({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-body" });
const spaceGrotesk = Space_Grotesk({ subsets: ["latin"], weight: ["500", "600"], variable: "--font-head" });

export const metadata: Metadata = {
  title: "Assistant RH MedNumTrust",
  description: "Assistant RH : réponses tirées des politiques et de la base RH autorisée.",
  icons: {
    icon: [{ url: "/favicon.svg", type: "image/svg+xml" }, { url: "/favicon-32.png", type: "image/png", sizes: "32x32" }],
    apple: "/apple-touch-icon.png",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  // The font classes sit on <body>, so they win over the fallback names in tokens.css. next-themes changes <html> before React starts.
  return (
    <html lang="fr" suppressHydrationWarning>
      <body className={`${inter.variable} ${spaceGrotesk.variable}`}><ThemeProvider>{children}</ThemeProvider></body>
    </html>
  );
}
