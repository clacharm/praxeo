import { Link, useParams } from "react-router";

import { PortfolioCards } from "../components/pae/PortfolioCards";
import { SituationList } from "../components/situations/SituationList";
import { TraceList } from "../components/traces/TraceList";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1EnrollmentsList, useV1PortfoliosList, useV1SituationsList, useV1TracesList } from "../lib/api/generated/endpoints/v1/v1";

/** Fiche d'un étudiant, côté équipe : inscriptions, SAÉ suivies, PAÉ, traces, situations personnelles. */
export default function StudentPage() {
  const { uuid = "" } = useParams();
  const enrollments = useV1EnrollmentsList({ student: uuid });
  const situations = useV1SituationsList({ student: uuid, origin: "personal" });
  const saes = useV1SituationsList({ audience_of: uuid, origin: "institutional" });
  const traces = useV1TracesList({ student: uuid });
  const portfolios = useV1PortfoliosList({ student: uuid });
  const student = enrollments.data?.results[0]?.student;
  usePageTitle(student ? `${student.first_name} ${student.last_name}` : "Étudiant");

  if (enrollments.isError) return <p role="alert">Impossible de charger la fiche de l'étudiant.</p>;
  if (!enrollments.data) return <p role="status">Chargement de la fiche…</p>;
  if (!student) return <p role="alert">Cet étudiant n'existe pas ou ne vous est pas accessible.</p>;

  const todo = traces.data?.results.filter((t) => t.context_status === "to_contextualize").length ?? 0;

  return (
    <article aria-labelledby="titre-etudiant" className="space-y-6">
      <p>
        <Link to="/etudiants" className="text-sm underline">
          ← Tous les étudiants
        </Link>
      </p>
      <h1 id="titre-etudiant" className="text-2xl font-bold">
        {student.first_name} {student.last_name}
      </h1>
      <p className="text-slate-700">
        {student.email && (
          <a href={`mailto:${student.email}`} className="underline">
            {student.email}
          </a>
        )}
      </p>
      <ul className="text-sm">
        {enrollments.data.results.map((e) => (
          <li key={e.uuid}>
            {e.semester_label}
            {e.track && ` · parcours ${e.track}`}
            {e.groups.length > 0 && ` · ${e.groups.join(", ")}`}
            {e.status === "archived" && " · archivé"}
          </li>
        ))}
      </ul>

      <section aria-labelledby="titre-sae-etudiant" className="space-y-2">
        <h2 id="titre-sae-etudiant" className="text-xl font-semibold">
          SAÉ et situations suivies
        </h2>
        {saes.isError && <p>Impossible de charger les situations.</p>}
        {saes.data &&
          (saes.data.results.length === 0 ? (
            <p className="text-slate-600">Aucune situation visible.</p>
          ) : (
            <ul className="divide-y divide-trait rounded-md border border-trait bg-white">
              {saes.data.results.map((sae) => {
                // Pas de compte de traces ici : on ne voit que celles des SAÉ dont on fait partie.
                return (
                  <li key={sae.uuid} className="flex flex-wrap items-baseline gap-x-4 gap-y-1 px-3 py-2">
                    <Link
                      to={`/situations/${sae.uuid}?onglet=suivi&groupe=tous&nom=${encodeURIComponent(student.last_name)}`}
                      className="font-medium text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis"
                    >
                      {sae.title}
                    </Link>
                    <span className="text-sm text-slate-600">{sae.semester_label}</span>
                    <Link
                      to={`/situations/${sae.uuid}/carnets/${student.uuid}`}
                      className="ml-auto text-sm text-vernis underline underline-offset-2"
                      aria-label={`Carnet dans ${sae.title}`}
                    >
                      Carnet
                    </Link>
                    <Link
                      to={`/situations/${sae.uuid}/evaluations/${student.uuid}`}
                      className="text-sm text-vernis underline underline-offset-2"
                      aria-label={`Évaluer dans ${sae.title}`}
                    >
                      Évaluer
                    </Link>
                  </li>
                );
              })}
            </ul>
          ))}
      </section>

      <section aria-labelledby="titre-pae-etudiant" className="space-y-2">
        <h2 id="titre-pae-etudiant" className="text-lg font-semibold">
          PAÉ
        </h2>
        <p>
          <Link to={`/etudiants/${uuid}/progression`} className="text-sm underline">
            Film de la progression de {student.first_name} {student.last_name}
          </Link>
        </p>
        {portfolios.isError && <p>Impossible de charger les PAÉ.</p>}
        {portfolios.data && <PortfolioCards portfolios={portfolios.data.results} empty="Aucun PAÉ visible." />}
      </section>

      <section aria-labelledby="titre-traces-etudiant" className="space-y-2">
        <h2 id="titre-traces-etudiant" className="text-lg font-semibold">
          Traces{traces.data && ` (${traces.data.count}, dont ${todo} à contextualiser)`}
        </h2>
        {traces.isError && <p>Impossible de charger les traces.</p>}
        {traces.data && <TraceList traces={traces.data.results} show="situation" empty="Aucune trace visible pour l'instant." />}
      </section>

      <section aria-labelledby="titre-perso-etudiant" className="space-y-2">
        <h2 id="titre-perso-etudiant" className="text-lg font-semibold">
          Situations personnelles
        </h2>
        {situations.isError && <p>Impossible de charger les situations.</p>}
        {situations.data && <SituationList situations={situations.data.results} empty="Aucune situation personnelle visible." />}
      </section>
    </article>
  );
}
