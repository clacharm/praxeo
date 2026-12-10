import { Link } from "react-router";

import { usePageTitle } from "../hooks/usePageTitle";

export default function NotFoundPage() {
  usePageTitle("Page introuvable");
  return (
    <section aria-labelledby="titre-404" className="space-y-4">
      <h1 id="titre-404" className="text-2xl font-bold">
        Page introuvable
      </h1>
      <p>
        Cette page n'existe pas. <Link to="/">Revenir à l'accueil</Link>
      </p>
    </section>
  );
}
