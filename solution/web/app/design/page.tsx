import type { Metadata } from "next";
import Gallery from "./Gallery";

export const metadata: Metadata = { title: "Composants — Assistant RH", robots: { index: false } };

// Every chat component in both themes, with invented content. No login: it reads no data.
export default function DesignPage() {
  return (
    <main className="max-w-none">
      <h1 className="mb-1 text-h1">Composants de l&apos;assistant RH</h1>
      <p className="mb-4 text-muted">Tous les textes et les chiffres de cette page sont des données d&apos;exemple.</p>
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
        <Gallery theme="light" title="Thème clair" />
        <Gallery theme="dark" title="Thème sombre" />
      </div>
    </main>
  );
}
