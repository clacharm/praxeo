import { usePageTitle } from "../hooks/usePageTitle";
import { useV1HealthRetrieve } from "../lib/api/generated/endpoints/v1/v1";

export default function HomePage() {
  usePageTitle("Accueil");
  const { data, isPending, isError } = useV1HealthRetrieve();

  let apiStatus = "vérification…";
  if (isError) apiStatus = "injoignable";
  else if (!isPending) apiStatus = data?.database === "ok" ? "disponible" : "dégradée";

  return (
    <section aria-labelledby="titre-accueil" className="space-y-4">
      <h1 id="titre-accueil" className="text-2xl font-bold">
        Praxeo
      </h1>
      <p>La plateforme de la démarche PAÉ et de l'approche par compétences.</p>
      <p role="status">État de l'API : {apiStatus}</p>
    </section>
  );
}
