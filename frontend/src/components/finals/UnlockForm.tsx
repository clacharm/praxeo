import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import { apiErrorMessages } from "../../lib/situations";
import { endOfDay } from "../../lib/finals";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";

/** Déblocage d'un étudiant en retard : il reçoit sa propre échéance ; un PAÉ final remis redevient modifiable. */
export function UnlockForm({ name, unlock, onDone }: { name: string; unlock: (until: string, comment: string) => Promise<unknown>; onDone?: () => void }) {
  const id = useId();
  const queryClient = useQueryClient();
  const [day, setDay] = useState("");
  const [comment, setComment] = useState("");
  const mutation = useMutation({
    mutationFn: () => unlock(endOfDay(day), comment),
    onSuccess: async () => {
      await queryClient.invalidateQueries();
      onDone?.();
    },
  });
  return (
    <form
      aria-label={`Débloquer le PAÉ final de ${name}`}
      className="space-y-2 rounded-md border border-trait bg-papier p-3"
      onSubmit={(e) => {
        e.preventDefault();
        mutation.mutate();
      }}
    >
      <p className="text-sm text-slate-700">{name} pourra rédiger et remettre son PAÉ final jusqu'à la nouvelle date, à 23 h 59.</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col text-sm" htmlFor={`${id}-jour`}>
          Nouvelle échéance
          <input id={`${id}-jour`} type="date" required className={INPUT} value={day} onChange={(e) => setDay(e.target.value)} />
        </label>
        <label className="flex min-w-60 flex-1 flex-col text-sm" htmlFor={`${id}-motif`}>
          Motif (facultatif)
          <input id={`${id}-motif`} className={INPUT} value={comment} onChange={(e) => setComment(e.target.value)} />
        </label>
      </div>
      {mutation.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(mutation.error).join(" ")}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={!day || mutation.isPending} className={BUTTON_PRIMARY}>
          Débloquer
        </button>
        {onDone && (
          <button type="button" className={BUTTON_SECONDARY} onClick={onDone}>
            Annuler
          </button>
        )}
      </div>
    </form>
  );
}
