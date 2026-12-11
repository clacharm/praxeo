import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import {
  getV1SituationsTeachersRetrieveQueryKey,
  useV1SituationsTeachersRetrieve,
  v1SituationsTeachersUpdate,
} from "../../lib/api/generated/endpoints/v1/v1";
import { apiErrorMessages } from "../../lib/situations";
import { BUTTON_SECONDARY, INPUT } from "../../lib/ui";

type Person = { uuid: string; first_name: string; last_name: string };
const fullName = (p: Person) => `${p.first_name} ${p.last_name}`;

/** Équipe enseignante, en lecture (présentation de la situation). */
export function TeachingTeamSummary({ situation }: { situation: string }) {
  const team = useV1SituationsTeachersRetrieve(situation, { query: { retry: false } });
  if (!team.data) return null;
  return (
    <section aria-labelledby="titre-equipe" className="space-y-1">
      <h2 id="titre-equipe" className="text-xl font-semibold">
        Équipe enseignante
      </h2>
      <p className="text-sm">{team.data.teachers.length === 0 ? "Aucun enseignant ajouté." : team.data.teachers.map(fullName).join(", ")}</p>
    </section>
  );
}

/** L'architecte compose l'équipe : ces enseignants évaluent et suivent, sans pouvoir modifier la situation. */
export function TeachingTeamEditor({ situation }: { situation: string }) {
  const id = useId();
  const queryClient = useQueryClient();
  const team = useV1SituationsTeachersRetrieve(situation);
  const [pick, setPick] = useState("");
  const save = useMutation({
    mutationFn: (teachers: string[]) => v1SituationsTeachersUpdate(situation, { teachers }),
    onSuccess: (data) => {
      queryClient.setQueryData(getV1SituationsTeachersRetrieveQueryKey(situation), data);
      setPick("");
    },
  });
  if (!team.data) return null;
  const current = team.data.teachers.map((t) => t.uuid);

  return (
    <section aria-labelledby={`${id}-titre`} className="space-y-3 rounded-md border border-trait bg-white p-4">
      <h2 id={`${id}-titre`} className="text-lg font-semibold">
        Équipe enseignante
      </h2>
      <p className="text-sm text-slate-700">
        Les enseignants de la situation évaluent et suivent ses étudiants, et voient leurs PAÉ. Ils ne peuvent pas la modifier.
      </p>
      {team.data.teachers.length === 0 ? (
        <p className="text-sm text-slate-600">Aucun enseignant ajouté.</p>
      ) : (
        <ul className="space-y-1">
          {team.data.teachers.map((t) => (
            <li key={t.uuid} className="flex items-center justify-between gap-3">
              {fullName(t)}
              <button
                type="button"
                className="text-sm text-red-800 underline"
                disabled={save.isPending}
                onClick={() => save.mutate(current.filter((u) => u !== t.uuid))}
              >
                Retirer {fullName(t)}
              </button>
            </li>
          ))}
        </ul>
      )}
      {team.data.candidates.length > 0 && (
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex flex-col gap-1">
            <label htmlFor={`${id}-ajout`} className="text-sm font-medium">
              Ajouter un collègue
            </label>
            <select id={`${id}-ajout`} className={INPUT} value={pick} onChange={(e) => setPick(e.target.value)}>
              <option value="">Choisir…</option>
              {team.data.candidates.map((c) => (
                <option key={c.uuid} value={c.uuid}>
                  {c.last_name} {c.first_name}
                </option>
              ))}
            </select>
          </div>
          <button type="button" className={BUTTON_SECONDARY} disabled={!pick || save.isPending} onClick={() => save.mutate([...current, pick])}>
            Ajouter à l'équipe
          </button>
        </div>
      )}
      {save.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(save.error).join(" ")}
        </p>
      )}
    </section>
  );
}
