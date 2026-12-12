import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import { useV1FinalRequestsTargetsList, v1FinalRequestsCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { TemplatesEnum } from "../../lib/api/generated/model";
import { TEMPLATES_LABELS, endOfDay } from "../../lib/finals";
import { apiErrorMessages } from "../../lib/situations";
import { BUTTON_PRIMARY, INPUT } from "../../lib/ui";

/** Le directeur des études demande un PAÉ final à un semestre : toutes les compétences, ou une partie (1/4, 2/4…). */
export function NewRequest() {
  const id = useId();
  const queryClient = useQueryClient();
  const targets = useV1FinalRequestsTargetsList();
  const [semester, setSemester] = useState("");
  const [competences, setCompetences] = useState<string[]>([]);
  const [day, setDay] = useState("");
  const [title, setTitle] = useState("PAÉ final");
  const [instructions, setInstructions] = useState("");
  const [templates, setTemplates] = useState<TemplatesEnum>("guided");
  const create = useMutation({
    mutationFn: () => v1FinalRequestsCreate({ semester, competences, due_at: endOfDay(day), title, instructions, templates }),
    onSuccess: () => {
      setSemester("");
      setCompetences([]);
      setDay("");
      setInstructions("");
      return queryClient.invalidateQueries();
    },
  });
  const options = targets.data ?? [];
  if (options.length === 0) return null;
  const chosen = options.find((t) => t.semester === semester);

  return (
    <form
      aria-labelledby={`${id}-titre`}
      className="space-y-3 rounded-lg border border-trait bg-white p-5"
      onSubmit={(e) => {
        e.preventDefault();
        create.mutate();
      }}
    >
      <h2 id={`${id}-titre`} className="font-display text-lg font-semibold">
        Demander un PAÉ final
      </h2>
      <div className="flex flex-wrap gap-4">
        <label className="flex flex-col text-sm" htmlFor={`${id}-semestre`}>
          Semestre
          <select
            id={`${id}-semestre`}
            required
            className={INPUT}
            value={semester}
            onChange={(e) => {
              setSemester(e.target.value);
              const next = options.find((t) => t.semester === e.target.value);
              setCompetences(next ? next.competences.map((c) => c.uuid) : []);
            }}
          >
            <option value="">Choisir…</option>
            {options.map((t) => (
              <option key={t.semester} value={t.semester}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col text-sm" htmlFor={`${id}-titre-demande`}>
          Titre
          <input id={`${id}-titre-demande`} required maxLength={120} className={INPUT} value={title} onChange={(e) => setTitle(e.target.value)} />
        </label>
        <label className="flex flex-col text-sm" htmlFor={`${id}-echeance`}>
          Échéance (23 h 59)
          <input id={`${id}-echeance`} type="date" required className={INPUT} value={day} onChange={(e) => setDay(e.target.value)} />
        </label>
      </div>
      {chosen && (
        <fieldset className="space-y-1">
          <legend className="text-sm font-semibold">
            Compétences demandées ({competences.length}/{chosen.competences.length})
          </legend>
          <p className="text-sm text-slate-600">
            Le document a une partie par compétence demandée. Un étudiant n'a que les compétences de son parcours.
          </p>
          <div className="flex flex-wrap gap-x-5 gap-y-1">
            {chosen.competences.map((c) => (
              <label key={c.uuid} className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={competences.includes(c.uuid)}
                  onChange={(e) => setCompetences(e.target.checked ? [...competences, c.uuid] : competences.filter((x) => x !== c.uuid))}
                />
                {c.number}. {c.short_name}
                {c.track && <span className="text-sm text-slate-600">({c.track})</span>}
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <label className="flex flex-col text-sm" htmlFor={`${id}-trames`}>
        Trame du document
        <select id={`${id}-trames`} className={`${INPUT} max-w-xs`} value={templates} onChange={(e) => setTemplates(e.target.value as TemplatesEnum)}>
          {(Object.keys(TEMPLATES_LABELS) as TemplatesEnum[]).map((t) => (
            <option key={t} value={t}>
              {TEMPLATES_LABELS[t]}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col text-sm" htmlFor={`${id}-consignes`}>
        Consignes (facultatives)
        <textarea id={`${id}-consignes`} rows={3} className={INPUT} value={instructions} onChange={(e) => setInstructions(e.target.value)} />
      </label>
      {create.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(create.error).join(" ")}
        </p>
      )}
      <button type="submit" disabled={!semester || competences.length === 0 || !day || create.isPending} className={BUTTON_PRIMARY}>
        Demander le PAÉ final
      </button>
    </form>
  );
}
