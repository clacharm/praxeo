import { PortfolioCards } from "../components/pae/PortfolioCards";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1PortfoliosList } from "../lib/api/generated/endpoints/v1/v1";

/** « Mon PAÉ » : un PAÉ par compétence ouverte. */
export default function PaePage() {
  usePageTitle("Mon PAÉ");
  const portfolios = useV1PortfoliosList();
  return (
    <section aria-labelledby="titre-pae" className="space-y-4">
      <h1 id="titre-pae" className="text-2xl font-bold">
        Mon PAÉ
      </h1>
      <p className="text-slate-700">
        Un PAÉ par compétence ouverte à votre semestre. Ajoutez-y des preuves : une trace de votre bibliothèque, les AC qu'elle
        démontre et votre analyse « prouver ».
      </p>
      {portfolios.isError && <p role="alert">Impossible de charger vos PAÉ.</p>}
      {!portfolios.data && !portfolios.isError && <p role="status">Chargement…</p>}
      {portfolios.data && (
        <PortfolioCards portfolios={portfolios.data.results} empty="Aucune compétence n'est ouverte : vous n'avez pas d'inscription active." />
      )}
    </section>
  );
}
