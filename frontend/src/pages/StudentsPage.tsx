import { useId, useState } from "react";

import { EnrollmentTable } from "../components/students/EnrollmentTable";
import { ScoDocCard } from "../components/students/ScoDocCard";
import { StudentImportCard } from "../components/students/StudentImportCard";
import { useMe } from "../hooks/useMe";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1SemestersList } from "../lib/api/generated/endpoints/v1/v1";

export default function StudentsPage() {
  usePageTitle("Étudiants");
  const selectId = useId();
  const { directorOf } = useMe();
  const semesters = useV1SemestersList();
  const [chosen, setChosen] = useState("");

  const list = semesters.data?.results ?? [];
  const semester = chosen || list[0]?.uuid || "";

  return (
    <section aria-labelledby="titre-etudiants" className="space-y-6">
      <h1 id="titre-etudiants" className="text-2xl font-bold">
        Étudiants
      </h1>

      {directorOf.length > 0 && <ScoDocCard />}
      {directorOf.map((code) => (
        <StudentImportCard key={code} department={code} />
      ))}

      <section aria-labelledby="titre-liste" className="space-y-3">
        <h2 id="titre-liste" className="text-lg font-semibold">
          Inscrits par semestre
        </h2>
        {semesters.isError && <p role="alert">Impossible de charger les semestres.</p>}
        {semesters.isSuccess && list.length === 0 && <p>Aucun semestre visible pour l'instant.</p>}
        {list.length > 0 && (
          <>
            <div className="flex items-center gap-2">
              <label htmlFor={selectId}>Semestre</label>
              <select
                id={selectId}
                className="rounded border border-slate-300 px-2 py-1"
                value={semester}
                onChange={(e) => setChosen(e.target.value)}
              >
                {list.map((s) => (
                  <option key={s.uuid} value={s.uuid}>
                    {s.department} · S{s.number} · {s.academic_year}
                  </option>
                ))}
              </select>
            </div>
            <EnrollmentTable semester={semester} />
          </>
        )}
      </section>
    </section>
  );
}
