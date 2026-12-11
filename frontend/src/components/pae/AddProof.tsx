import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useNavigate } from "react-router";

import { useV1TracesList, v1ProofsCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { PortfolioOutcome, Trace } from "../../lib/api/generated/model";
import { apiErrorMessages } from "../../lib/situations";

function TraceOption({ trace: t }: { trace: Trace }) {
  return (
    <option value={t.uuid}>
      {t.title} ({t.situation.title}
      {t.uses.length > 0 && `, déjà utilisée : ${t.uses.map((u) => u.competence).join(", ")}`})
    </option>
  );
}

/**
 * Ajouter une preuve à un PAÉ : choisir une trace de sa bibliothèque (elle n'est pas copiée).
 * En choisissant d'abord l'AC visé, les traces reliées à cet AC sont proposées en premier.
 */
export function AddProof({ portfolio, student, outcomes }: { portfolio: string; student: string; outcomes: readonly PortfolioOutcome[] }) {
  const id = useId();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const traces = useV1TracesList({ student });
  const [outcome, setOutcome] = useState("");
  const [trace, setTrace] = useState("");

  const list = traces.data?.results ?? [];
  const showing = (t: Trace, ac: string) => t.outcomes.some((o) => o.uuid === ac);
  const linked = outcome ? list.filter((t) => showing(t, outcome)) : [];
  const others = outcome ? list.filter((t) => !showing(t, outcome)) : list;

  const create = useMutation({
    mutationFn: () => {
      if (!outcome) return v1ProofsCreate({ portfolio, trace }); // le serveur reprend les AC de la trace
      // AC visé, plus les AC de ce PAÉ que la trace montre déjà.
      const open = new Set(outcomes.map((o) => o.uuid));
      const chosen = list.find((t) => t.uuid === trace)?.outcomes.map((o) => o.uuid).filter((o) => open.has(o)) ?? [];
      return v1ProofsCreate({ portfolio, trace, outcomes: [...new Set([outcome, ...chosen])] });
    },
    onSuccess: (proof) => {
      void queryClient.invalidateQueries();
      void navigate(`/preuves/${proof.uuid}`);
    },
  });

  if (traces.isError) return <p role="alert">Impossible de charger votre bibliothèque.</p>;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (trace) create.mutate();
      }}
      className="flex flex-wrap items-end gap-3 rounded border border-slate-200 p-4"
    >
      <div className="flex min-w-64 flex-1 flex-col">
        <label htmlFor={`${id}-ac`} className="font-semibold">
          AC à prouver (facultatif)
        </label>
        <select
          id={`${id}-ac`}
          className="rounded border border-slate-300 px-2 py-1"
          value={outcome}
          onChange={(e) => setOutcome(e.target.value)}
        >
          <option value="">— Tous les AC —</option>
          {outcomes.map((o) => {
            const count = list.filter((t) => showing(t, o.uuid)).length;
            return (
              <option key={o.uuid} value={o.uuid}>
                {o.code} {o.text} ({count === 0 ? "aucune trace" : `${count} trace${count > 1 ? "s" : ""}`})
              </option>
            );
          })}
        </select>
      </div>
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
          {outcome ? (
            <>
              <optgroup label="Traces reliées à cet AC">
                {linked.map((t) => (
                  <TraceOption key={t.uuid} trace={t} />
                ))}
              </optgroup>
              <optgroup label="Autres traces">
                {others.map((t) => (
                  <TraceOption key={t.uuid} trace={t} />
                ))}
              </optgroup>
            </>
          ) : (
            others.map((t) => <TraceOption key={t.uuid} trace={t} />)
          )}
        </select>
        {outcome && linked.length === 0 && (
          <p className="text-sm text-slate-600">
            Aucune trace n'est encore reliée à cet AC : indiquez-le sur la page d'une trace, ou choisissez parmi les autres.
          </p>
        )}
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
