import { Link } from "react-router";

import { useV1AssessmentsRosterList } from "../../lib/api/generated/endpoints/v1/v1";

/** Étudiants d'une situation et l'état de leur évaluation, pour qui peut évaluer. Rien sinon. */
export function AssessmentRoster({ situation }: { situation: string }) {
  const roster = useV1AssessmentsRosterList({ situation }, { query: { retry: false } });
  if (!roster.data) return null;
  return (
    <section aria-labelledby="titre-evaluations" className="space-y-2">
      <h2 id="titre-evaluations" className="text-lg font-semibold">
        Évaluations
      </h2>
      {roster.data.length === 0 ? (
        <p className="text-slate-600">Aucun étudiant inscrit.</p>
      ) : (
        <ul className="grid gap-1 sm:grid-cols-2">
          {roster.data.map((r) => (
            <li key={r.student.uuid} className="flex justify-between gap-3 rounded border border-slate-200 px-3 py-1">
              <Link to={`/situations/${situation}/evaluations/${r.student.uuid}`} className="text-praxeo-700 underline">
                {r.student.last_name} {r.student.first_name}
              </Link>
              <span className="text-sm text-slate-600">
                {r.assessment === null ? "à évaluer" : r.assessment.published_at ? "publiée" : "brouillon"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
