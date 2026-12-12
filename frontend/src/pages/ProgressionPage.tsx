import { Link, useParams } from "react-router";

import { ProgressionFilm } from "../components/pae/ProgressionFilm";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1AssessmentsFilmRetrieve, useV1EnrollmentsList } from "../lib/api/generated/endpoints/v1/v1";

/** Film de la progression : « Ma progression » pour l'étudiant, ou celle d'un étudiant depuis sa fiche. */
export default function ProgressionPage() {
  const { uuid } = useParams();
  const film = useV1AssessmentsFilmRetrieve(uuid ? { student: uuid } : undefined);
  const enrollments = useV1EnrollmentsList({ student: uuid ?? "" }, { query: { enabled: Boolean(uuid) } });
  const student = enrollments.data?.results[0]?.student;
  const name = student ? `${student.first_name} ${student.last_name}` : null;
  usePageTitle(uuid ? `Progression${name ? ` de ${name}` : ""}` : "Ma progression");

  return (
    <section aria-labelledby="titre-progression" className="space-y-4">
      {uuid && (
        <p>
          <Link to={`/etudiants/${uuid}`} className="text-sm underline">
            ← Fiche de {name ?? "l'étudiant"}
          </Link>
        </p>
      )}
      <h1 id="titre-progression" className="text-2xl font-bold">
        {uuid ? `Progression${name ? ` de ${name}` : ""}` : "Ma progression"}
      </h1>
      <p className="max-w-prose text-slate-700">
        Chaque évaluation publiée est une image du film, dans l'ordre. Chacune est montrée avec la grille utilisée ce jour-là,
        même si la grille a changé depuis.
      </p>
      {film.isError && <p role="alert">Impossible de charger le film de la progression.</p>}
      {!film.data && !film.isError && <p role="status">Chargement du film…</p>}
      {film.data && <ProgressionFilm key={uuid ?? "moi"} film={film.data} />}
    </section>
  );
}
