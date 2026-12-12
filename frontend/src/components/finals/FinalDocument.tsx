import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import { v1FinalsSavePartCreate, v1FinalsSubmitCreate, v1FinalsUnlockCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { FinalPart, FinalPortfolio } from "../../lib/api/generated/model";
import { STATE_LABELS, formatDeadline } from "../../lib/finals";
import { apiErrorMessages } from "../../lib/situations";
import { BUTTON_PRIMARY, BUTTON_SECONDARY } from "../../lib/ui";
import { UnlockForm } from "./UnlockForm";

const fullName = (u: { first_name: string; last_name: string }) => `${u.first_name} ${u.last_name}`;

/** Une partie du document : la compétence, et le texte de l'étudiant. */
function Part({ final, part, editable }: { final: string; part: FinalPart; editable: boolean }) {
  const id = useId();
  const queryClient = useQueryClient();
  const [text, setText] = useState(part.text);
  const save = useMutation({
    mutationFn: () => v1FinalsSavePartCreate(final, { competence: part.competence.uuid, text }),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const heading = `Compétence ${part.competence.number} : ${part.competence.short_name}`;
  return (
    <section aria-labelledby={`${id}-titre`} className="space-y-2 border-t border-trait pt-4">
      <h3 id={`${id}-titre`} className="font-display text-lg font-semibold">
        {heading}
      </h3>
      <p className="text-sm text-slate-600">{part.competence.name}</p>
      {editable ? (
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <label htmlFor={`${id}-texte`} className="sr-only">
            Texte de la partie {heading}
          </label>
          <textarea
            id={`${id}-texte`}
            rows={8}
            className="w-full rounded-md border border-trait bg-white px-3 py-2 focus:border-vernis"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          {save.isError && (
            <p role="alert" className="text-red-800">
              {apiErrorMessages(save.error).join(" ")}
            </p>
          )}
          <div className="flex items-center gap-3">
            <button type="submit" disabled={save.isPending || text === part.text} className={BUTTON_SECONDARY}>
              Enregistrer la partie
            </button>
            {save.isSuccess && text === part.text && (
              <span role="status" className="text-sm text-vernis">
                Partie enregistrée
              </span>
            )}
          </div>
        </form>
      ) : (
        <p className="whitespace-pre-line">{part.text || <span className="text-slate-500">Partie pas encore rédigée.</span>}</p>
      )}
    </section>
  );
}

/** Remise en deux temps : l'étudiant confirme, puis le document est figé. */
function Submit({ final }: { final: FinalPortfolio }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const submit = useMutation({
    mutationFn: () => v1FinalsSubmitCreate(final.uuid),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  return (
    <div className="space-y-2 border-t border-trait pt-4">
      {submit.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(submit.error).join(" ")}
        </p>
      )}
      {confirming ? (
        <div className="space-y-2 rounded-md border border-vernis bg-vernis-soft p-3">
          <p>Une fois remis, votre PAÉ final ne se modifie plus. Enregistrez d'abord chaque partie.</p>
          <div className="flex gap-2">
            <button type="button" className={BUTTON_PRIMARY} disabled={submit.isPending} onClick={() => submit.mutate()}>
              Confirmer la remise
            </button>
            <button type="button" className={BUTTON_SECONDARY} onClick={() => setConfirming(false)}>
              Annuler
            </button>
          </div>
        </div>
      ) : (
        <button type="button" className={BUTTON_PRIMARY} onClick={() => setConfirming(true)}>
          Remettre mon PAÉ final
        </button>
      )}
    </div>
  );
}

/** Situation du document : échéance, remise, ou échéance passée (seul un déblocage le rouvre). */
function Status({ final }: { final: FinalPortfolio }) {
  if (final.state === "submitted")
    return <p className="font-semibold text-vernis">Remis le {formatDeadline(final.submitted_at as string)}.</p>;
  if (!final.is_open)
    return (
      <p role="note" className="rounded-md border border-amber-500 bg-amber-50 px-3 py-2 text-amber-900">
        L'échéance du {formatDeadline(final.deadline)} est passée. {final.can_unlock
          ? "Vous pouvez débloquer ce PAÉ final ci-dessous."
          : "Demandez à votre référent PAÉ de débloquer votre PAÉ final pour le terminer."}
      </p>
    );
  return (
    <p>
      À remettre avant le <strong>{formatDeadline(final.deadline)}</strong>
      {final.extended_until && " (échéance repoussée après un déblocage)"}.
    </p>
  );
}

/** PAÉ final : un document global, une partie par compétence demandée. */
export function FinalDocument({ final, showStudent = false }: { final: FinalPortfolio; showStudent?: boolean }) {
  const [unlocking, setUnlocking] = useState(false);
  const name = fullName(final.student);
  return (
    <article aria-labelledby={`final-${final.uuid}`} className="space-y-4 rounded-lg border border-trait bg-white p-5">
      <header className="space-y-1">
        <h2 id={`final-${final.uuid}`} className="font-display text-xl font-bold">
          {final.request.title}
          {showStudent && ` de ${name}`}
        </h2>
        <p className="text-sm text-slate-600">
          {STATE_LABELS[final.state]}, {final.parts.length} {final.parts.length > 1 ? "parties" : "partie"}
        </p>
        <Status final={final} />
      </header>
      {final.request.instructions && (
        <div className="rounded-md bg-papier px-3 py-2">
          <h3 className="text-sm font-semibold">Consignes</h3>
          <p className="whitespace-pre-line text-sm">{final.request.instructions}</p>
        </div>
      )}
      {final.parts.map((part) => (
        <Part key={`${part.competence.uuid}-${final.can_edit}`} final={final.uuid} part={part} editable={final.can_edit} />
      ))}
      {final.can_edit && <Submit final={final} />}
      {final.can_unlock &&
        (unlocking ? (
          <UnlockForm
            name={name}
            unlock={(until, comment) => v1FinalsUnlockCreate(final.uuid, { until, comment })}
            onDone={() => setUnlocking(false)}
          />
        ) : (
          <button type="button" className={BUTTON_SECONDARY} onClick={() => setUnlocking(true)}>
            Débloquer ce PAÉ final
          </button>
        ))}
      {final.events.length > 0 && (
        <section aria-label="Historique" className="border-t border-trait pt-3 text-sm text-slate-700">
          <h3 className="font-semibold">Historique</h3>
          <ul className="list-disc pl-5">
            {final.events.map((e, i) => (
              <li key={i}>
                {e.kind === "submitted" ? "Remis" : `Débloqué jusqu'au ${formatDeadline(e.until as string)}`} le {formatDeadline(e.at)}
                {e.author && `, par ${fullName(e.author)}`}
                {e.comment && ` : ${e.comment}`}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  );
}
