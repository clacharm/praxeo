import { Link, useParams } from "react-router";

import { LogbookBoard } from "../components/logbook/LogbookBoard";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1AssessmentsRosterList, useV1SituationsRetrieve } from "../lib/api/generated/endpoints/v1/v1";
import { ofName } from "../lib/assessment";

/** Carnet de suivi d'un étudiant, vu par l'équipe de la situation (lecture seule). */
export default function LogbookPage() {
  const { uuid = "", student = "" } = useParams();
  const situation = useV1SituationsRetrieve(uuid);
  const roster = useV1AssessmentsRosterList({ situation: uuid }, { query: { retry: false } });
  const person = roster.data?.find((r) => r.student.uuid === student)?.student;
  const title = `Carnet ${ofName(person ? `${person.first_name} ${person.last_name}` : "l'étudiant")}`;
  usePageTitle(title);

  if (situation.isError || roster.isError) return <p role="alert">Vous ne suivez pas cette situation.</p>;
  const s = situation.data;
  if (!s || !roster.data) return <p role="status">Chargement…</p>;
  if (!person) return <p role="alert">Cet étudiant ne participe pas à cette situation.</p>;

  return (
    <article aria-labelledby="titre-page-carnet" className="space-y-5">
      <p className="flex flex-wrap gap-4 text-sm">
        <Link to={`/situations/${s.uuid}?onglet=suivi`} className="underline">
          ← {s.title}
        </Link>
        <Link to={`/etudiants/${student}`} className="underline">
          Fiche et PAÉ
        </Link>
        <Link to={`/situations/${s.uuid}/evaluations/${student}`} className="underline">
          Évaluer
        </Link>
      </p>
      <h1 id="titre-page-carnet" className="text-2xl font-bold">
        {title}
      </h1>
      <LogbookBoard situation={s.uuid} student={student} editable={false} period={{ start: s.starts_on, end: s.ends_on }} />
    </article>
  );
}
