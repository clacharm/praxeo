import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { useMe } from "../hooks/useMe";
import { usePageTitle } from "../hooks/usePageTitle";
import {
  getV1MeGroupsListQueryKey,
  useV1MeGroupsList,
  useV1SemestersList,
  v1MeGroupsUpdate,
} from "../lib/api/generated/endpoints/v1/v1";
import type { Semester } from "../lib/api/generated/model";
import { apiErrorMessages } from "../lib/situations";
import { BUTTON_PRIMARY } from "../lib/ui";

const KIND_ORDER = { td: 0, tp: 1, other: 2 } as const;

function label(s: Semester): string {
  return `S${s.number} · ${s.academic_year} · ${s.department}`;
}

/** Mes groupes : l'enseignant coche les groupes de TD ou de TP qu'il suit. Ils filtrent ses vues par défaut. */
export default function MyGroupsPage() {
  usePageTitle("Mes groupes");
  const { me, hasRole } = useMe();
  const queryClient = useQueryClient();
  const semesters = useV1SemestersList({}, { query: { enabled: hasRole } });
  const followed = useV1MeGroupsList({ query: { enabled: hasRole } });
  const [chosen, setChosen] = useState<Set<string> | null>(null);
  const save = useMutation({
    mutationFn: (groups: string[]) => v1MeGroupsUpdate({ groups }),
    onSuccess: (groups) => {
      queryClient.setQueryData(getV1MeGroupsListQueryKey(), groups);
      setChosen(null);
    },
  });

  if (me && !hasRole) return <p>Cette page est réservée aux enseignants.</p>;
  if (semesters.isError || followed.isError) return <p role="alert">Impossible de charger les groupes.</p>;
  if (!semesters.data || !followed.data) return <p role="status">Chargement…</p>;

  const selected = chosen ?? new Set(followed.data.map((g) => g.uuid));
  const toggle = (uuid: string, on: boolean) => {
    const next = new Set(selected);
    if (on) next.add(uuid);
    else next.delete(uuid);
    setChosen(next);
    save.reset();
  };
  const withGroups = semesters.data.results
    .filter((s) => s.groups.length > 0)
    .sort((a, b) => b.academic_year.localeCompare(a.academic_year) || a.department.localeCompare(b.department) || a.number - b.number);

  return (
    <section aria-labelledby="titre-mes-groupes" className="space-y-5">
      <div className="space-y-2">
        <h1 id="titre-mes-groupes" className="text-3xl font-bold">
          Mes groupes
        </h1>
        <p className="max-w-2xl text-slate-700">
          Cochez les groupes de TD ou de TP que vous suivez. Dans les{" "}
          <Link to="/situations" className="text-vernis underline underline-offset-2">
            situations
          </Link>
          , vous verrez d'abord leurs étudiants ; un filtre permet toujours de voir tout le monde.
        </p>
      </div>
      <form
        aria-label="Mes groupes"
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate([...selected]);
        }}
      >
        {withGroups.length === 0 && <p className="text-slate-600">Aucun groupe n'est encore défini dans vos départements.</p>}
        {withGroups.map((s) => (
          <fieldset key={s.uuid} className="rounded-md border border-trait bg-white p-4">
            <legend className="px-1 font-semibold">{label(s)}</legend>
            <div className="flex flex-wrap gap-x-6 gap-y-2">
              {[...s.groups]
                .sort((a, b) => KIND_ORDER[a.kind] - KIND_ORDER[b.kind] || a.name.localeCompare(b.name, "fr"))
                .map((g) => (
                  <label key={g.uuid} className="flex items-center gap-2">
                    <input type="checkbox" checked={selected.has(g.uuid)} onChange={(e) => toggle(g.uuid, e.target.checked)} />
                    {g.name}
                  </label>
                ))}
            </div>
          </fieldset>
        ))}
        {save.isError && (
          <p role="alert" className="text-red-800">
            {apiErrorMessages(save.error).join(" ")}
          </p>
        )}
        {save.isSuccess && (
          <p role="status" className="text-vernis">
            Groupes enregistrés.
          </p>
        )}
        <button type="submit" className={BUTTON_PRIMARY} disabled={save.isPending || chosen === null}>
          {save.isPending ? "Enregistrement…" : "Enregistrer mes groupes"}
        </button>
      </form>
    </section>
  );
}
