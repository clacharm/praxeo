import { useState } from "react";

import { useV1EnrollmentsList } from "../../lib/api/generated/endpoints/v1/v1";
import type { Semester } from "../../lib/api/generated/model";

type Props = {
  semester: Semester | undefined;
  groups: string[];
  students: string[];
  onGroupsChange: (value: string[]) => void;
  onStudentsChange: (value: string[]) => void;
};

function toggled(value: string[], uuid: string, checked: boolean): string[] {
  return checked ? [...value, uuid] : value.filter((v) => v !== uuid);
}

/** Public d'une SAÉ : des groupes du semestre et des étudiants choisis un par un ; rien coché = tout le semestre. */
export function AudiencePicker({ semester, groups, students, onGroupsChange, onStudentsChange }: Props) {
  const [filter, setFilter] = useState("");
  const enrollments = useV1EnrollmentsList(
    { semester: semester?.uuid ?? "", status: "active" },
    { query: { enabled: semester !== undefined } },
  );
  if (!semester) return <p className="text-sm text-slate-600">Choisissez d'abord un semestre.</p>;

  const needle = filter.trim().toLocaleLowerCase("fr");
  const roster = (enrollments.data?.results ?? [])
    .map((e) => e.student)
    .sort((a, b) => a.last_name.localeCompare(b.last_name, "fr") || a.first_name.localeCompare(b.first_name, "fr"));
  const shown = roster.filter(
    (s) => students.includes(s.uuid) || `${s.last_name} ${s.first_name}`.toLocaleLowerCase("fr").includes(needle),
  );
  const nobody = groups.length === 0 && students.length === 0;

  return (
    <div className="space-y-3 text-sm">
      <p role="status" className="text-slate-700">
        {nobody
          ? "Tous les étudiants du semestre voient cette situation. Cochez des groupes ou des étudiants pour la réserver."
          : "Seuls les étudiants des groupes cochés et les étudiants cochés voient cette situation."}
      </p>
      <fieldset className="rounded border border-slate-200 p-2">
        <legend className="px-1 font-semibold">Groupes</legend>
        {semester.groups.length === 0 ? (
          <p className="text-slate-600">Ce semestre n'a pas de groupe.</p>
        ) : (
          <div className="flex flex-wrap gap-4">
            {semester.groups.map((g) => (
              <label key={g.uuid} className="flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={groups.includes(g.uuid)}
                  onChange={(e) => onGroupsChange(toggled(groups, g.uuid, e.target.checked))}
                />
                {g.name}
              </label>
            ))}
          </div>
        )}
      </fieldset>
      <fieldset className="rounded border border-slate-200 p-2">
        <legend className="px-1 font-semibold">Étudiants</legend>
        {enrollments.isError ? (
          <p role="alert">Impossible de charger les étudiants du semestre.</p>
        ) : !enrollments.data ? (
          <p role="status">Chargement des étudiants…</p>
        ) : (
          <>
            <label className="mb-2 flex flex-col">
              Filtrer par nom
              <input
                type="search"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                className="rounded border border-slate-300 px-2 py-1"
              />
            </label>
            <div className="grid max-h-64 gap-1 overflow-y-auto sm:grid-cols-2">
              {shown.map((s) => (
                <label key={s.uuid} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={students.includes(s.uuid)}
                    onChange={(e) => onStudentsChange(toggled(students, s.uuid, e.target.checked))}
                  />
                  {s.last_name} {s.first_name}
                </label>
              ))}
            </div>
          </>
        )}
      </fieldset>
    </div>
  );
}
