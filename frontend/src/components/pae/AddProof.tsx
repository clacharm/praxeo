import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useNavigate } from "react-router";

import { useV1TracesList, v1ProofsCreate } from "../../lib/api/generated/endpoints/v1/v1";
import { apiErrorMessages } from "../../lib/situations";

/** Ajouter une preuve à un PAÉ : choisir une trace de sa bibliothèque (elle n'est pas copiée). */
export function AddProof({ portfolio, student }: { portfolio: string; student: string }) {
  const id = useId();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const traces = useV1TracesList({ student });
  const [trace, setTrace] = useState("");

  const create = useMutation({
    mutationFn: () => v1ProofsCreate({ portfolio, trace }),
    onSuccess: (proof) => {
      void queryClient.invalidateQueries();
      void navigate(`/preuves/${proof.uuid}`);
    },
  });

  if (traces.isError) return <p role="alert">Impossible de charger votre bibliothèque.</p>;
  const list = traces.data?.results ?? [];
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (trace) create.mutate();
      }}
      className="flex flex-wrap items-end gap-3 rounded border border-slate-200 p-4"
    >
      <div className="flex min-w-64 flex-1 flex-col">
        <label htmlFor={`${id}-trace`} className="font-semibold">
          Trace de ma bibliothèque
        </label>
        <select
          id={`${id}-trace`}
          className="rounded border border-slate-300 px-2 py-1"
          value={trace}
          onChange={(e) => setTrace(e.target.value)}
        >
          <option value="">— Choisir une trace —</option>
          {list.map((t) => (
            <option key={t.uuid} value={t.uuid}>
              {t.title} ({t.situation.title}
              {t.uses.length > 0 && `, déjà utilisée : ${t.uses.map((u) => u.competence).join(", ")}`})
            </option>
          ))}
        </select>
      </div>
      <button
        type="submit"
        disabled={!trace || create.isPending}
        className="rounded bg-praxeo-700 px-3 py-1.5 text-white disabled:opacity-50"
      >
        Ajouter comme preuve
      </button>
      {create.isError && (
        <p role="alert" className="w-full text-red-800">
          {apiErrorMessages(create.error).join(" ")}
        </p>
      )}
    </form>
  );
}
