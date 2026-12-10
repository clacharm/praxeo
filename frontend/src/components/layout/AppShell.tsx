import { Suspense } from "react";
import { Link, NavLink, Outlet } from "react-router";

import { useMe } from "../../hooks/useMe";
import { RegressionsLink } from "./RegressionsLink";

/** Coquille de l'application : lien d'évitement, en-tête, contenu principal. */
export function AppShell() {
  const { me, hasRole, followsRegressions } = useMe();
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:px-3 focus:py-2 focus:shadow"
      >
        Aller au contenu
      </a>
      <header className="border-b border-slate-200 bg-praxeo-50">
        <div className="mx-auto flex max-w-5xl items-center gap-6 px-4 py-3">
          <Link to="/" className="text-lg font-bold text-praxeo-700">
            Praxeo
          </Link>
          <nav aria-label="Navigation principale">
            <ul className="flex gap-4">
              <li>
                <NavLink to="/referentiel" className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
                  Référentiel
                </NavLink>
              </li>
              <li>
                <NavLink to="/situations" className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
                  Situations
                </NavLink>
              </li>
              {me?.is_student && (
                <li>
                  <NavLink to="/bibliotheque" className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
                    Bibliothèque
                  </NavLink>
                </li>
              )}
              {me?.is_student && (
                <li>
                  <NavLink to="/pae" className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
                    Mon PAÉ
                  </NavLink>
                </li>
              )}
              {hasRole && (
                <li>
                  <NavLink to="/etudiants" className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
                    Étudiants
                  </NavLink>
                </li>
              )}
              {followsRegressions && (
                <li>
                  <RegressionsLink />
                </li>
              )}
            </ul>
          </nav>
          {me && (
            <p className="ml-auto flex items-center gap-3 text-sm text-slate-700">
              <span>
                {me.first_name} {me.last_name}
              </span>
              {me.dev_login && (
                <a href="/auth/dev/" className="rounded border border-amber-500 bg-amber-50 px-2 py-0.5 text-amber-900 underline">
                  Changer de compte (dév.)
                </a>
              )}
            </p>
          )}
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
