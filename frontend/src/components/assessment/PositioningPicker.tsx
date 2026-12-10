import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId } from "react";

import { v1PositioningsCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { PositioningValueEnum } from "../../lib/api/generated/model";
import { POSITIONING_LABELS, POSITIONING_VALUES } from "../../lib/assessment";
import { apiErrorMessages } from "../../lib/situations";

type Props = { outcome: string; code: string; situation?: string; value?: PositioningValueEnum };

/** Positionnement de l'étudiant sur un AC (ajout seul : chaque choix est enregistré et daté). */
export function PositioningPicker({ outcome, code, situation, value }: Props) {
  const id = useId();
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: (next: PositioningValueEnum) => v1PositioningsCreate({ outcome, value: next, ...(situation ? { situation } : {}) }),
    onSuccess: () => void queryClient.invalidateQueries(),
  });
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <label htmlFor={`${id}-pos`} className="text-sm">
        Mon positionnement {code}
      </label>
      <select
        id={`${id}-pos`}
        className="rounded border border-slate-300 px-1 py-0.5 text-sm"
        value={value ?? ""}
        disabled={save.isPending}
        onChange={(e) => e.target.value && save.mutate(e.target.value as PositioningValueEnum)}
      >
        <option value="">— Me positionner —</option>
        {POSITIONING_VALUES.map((v) => (
          <option key={v} value={v}>
            {POSITIONING_LABELS[v]}
          </option>
        ))}
      </select>
      {save.isSuccess && (
        <span role="status" className="text-sm text-green-800">
          Enregistré
        </span>
      )}
      {save.isError && <span role="alert" className="text-sm text-red-800">{apiErrorMessages(save.error).join(" ")}</span>}
    </span>
  );
}
