import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import { getV1ProofsRetrieveQueryKey, v1ProofsPartialUpdate } from "../../lib/api/generated/endpoints/v1/v1";
import type { PortfolioDetail, Proof, ProofAnalysis } from "../../lib/api/generated/model";
import { PROVE_QUESTIONS } from "../../lib/pae";
import { apiErrorMessages } from "../../lib/situations";

function toggle<T>(list: readonly T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

/** AC, CE cités et analyse « prouver » d'une preuve. Lecture seule sans droit de modifier. */
export function ProofForm({ proof, portfolio }: { proof: Proof; portfolio: PortfolioDetail }) {
  const id = useId();
  const queryClient = useQueryClient();
  const [outcomes, setOutcomes] = useState<string[]>(proof.outcomes.map((o) => o.uuid));
  const [components, setComponents] = useState<number[]>(proof.components.map((c) => c.id));
  const [analysis, setAnalysis] = useState<ProofAnalysis>({ ...proof.analysis });
  const [saved, setSaved] = useState(false);

  const save = useMutation({
    mutationFn: () => v1ProofsPartialUpdate(proof.uuid, { outcomes, components, analysis }),
    onSuccess: (updated) => {
      queryClient.setQueryData(getV1ProofsRetrieveQueryKey(proof.uuid), updated);
      void queryClient.invalidateQueries(); // compteurs du PAÉ, listes de preuves
      setAnalysis({ ...updated.analysis }); // valeurs nettoyées par le serveur
      setSaved(true);
    },
  });
  const changed = () => setSaved(false);

  if (!proof.can_edit) {
    return (
      <div className="space-y-4">
        <section aria-labelledby={`${id}-ac`}>
          <h2 id={`${id}-ac`} className="text-lg font-semibold">
            Apprentissages critiques
          </h2>
          <ul className="list-inside list-disc">
            {proof.outcomes.map((o) => (
              <li key={o.uuid}>
                {o.code} — {o.text}
              </li>
            ))}
          </ul>
          {proof.outcomes.length === 0 && <p className="text-slate-600">Aucun AC rattaché.</p>}
        </section>
        {proof.components.length > 0 && (
          <p>
            <span className="font-semibold">CE cités : </span>
            {proof.components.map((c) => c.code).join(", ")}
          </p>
        )}
        <dl className="space-y-2">
          {PROVE_QUESTIONS.map((q) => (
            <div key={q.key}>
              <dt className="font-semibold">{q.label}</dt>
              <dd className="whitespace-pre-line">{proof.analysis[q.key] || "—"}</dd>
            </div>
          ))}
        </dl>
      </div>
    );
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
      className="space-y-4"
    >
      <fieldset className="space-y-1">
        <legend className="text-lg font-semibold">Quels AC cette trace démontre-t-elle ?</legend>
        {portfolio.outcomes.map((o) => (
          <label key={o.uuid} className="flex items-start gap-2">
            <input
              type="checkbox"
              className="mt-1"
              checked={outcomes.includes(o.uuid)}
              onChange={() => {
                setOutcomes(toggle(outcomes, o.uuid));
                changed();
              }}
            />
            <span>
              <span className="font-semibold">{o.code}</span> {o.text}
              {o.level > 1 && <span className="text-sm text-slate-600"> (niveau {o.level})</span>}
            </span>
          </label>
        ))}
      </fieldset>

      {portfolio.components.length > 0 && (
        <fieldset className="space-y-1">
          <legend className="text-lg font-semibold">Composantes essentielles citées</legend>
          {portfolio.components.map((c) => (
            <label key={c.id} className="flex items-start gap-2">
              <input
                type="checkbox"
                className="mt-1"
                checked={components.includes(c.id)}
                onChange={() => {
                  setComponents(toggle(components, c.id));
                  changed();
                }}
              />
              <span>
                <span className="font-semibold">{c.code}</span> {c.text}
              </span>
            </label>
          ))}
        </fieldset>
      )}

      <fieldset className="space-y-3">
        <legend className="text-lg font-semibold">Prouver</legend>
        {PROVE_QUESTIONS.map((q) => (
          <div key={q.key} className="flex flex-col">
            <label htmlFor={`${id}-${q.key}`} className="font-semibold">
              {q.label}
            </label>
            <p id={`${id}-${q.key}-aide`} className="text-sm text-slate-600">
              {q.hint}
            </p>
            <textarea
              id={`${id}-${q.key}`}
              aria-describedby={`${id}-${q.key}-aide`}
              rows={3}
              className="rounded border border-slate-300 px-2 py-1"
              value={analysis[q.key] ?? ""}
              onChange={(e) => {
                setAnalysis({ ...analysis, [q.key]: e.target.value });
                changed();
              }}
            />
          </div>
        ))}
      </fieldset>

      {save.isError && (
        <ul role="alert" className="list-inside list-disc text-red-800">
          {apiErrorMessages(save.error).map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
      {saved && <p role="status">Preuve enregistrée.</p>}
      <button type="submit" disabled={save.isPending} className="rounded bg-praxeo-700 px-3 py-1.5 text-white disabled:opacity-50">
        Enregistrer la preuve
      </button>
    </form>
  );
}
