import { Suspense } from "react";
import { Link, Outlet } from "react-router";

/** Coquille de l'application : lien d'évitement, en-tête, contenu principal. */
export function AppShell() {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:px-3 focus:py-2 focus:shadow"
      >
        Aller au contenu
      </a>
      <header className="border-b border-slate-200 bg-praxeo-50">
        <div className="mx-auto flex max-w-5xl items-center px-4 py-3">
          <Link to="/" className="text-lg font-bold text-praxeo-700">
            Praxeo
          </Link>
        </div>
      </header>
      <main id="contenu" tabIndex={-1} className="mx-auto max-w-5xl px-4 py-6 focus:outline-none">
        <Suspense fallback={<p role="status">Chargement…</p>}>
          <Outlet />
        </Suspense>
      </main>
    </div>
  );
}
