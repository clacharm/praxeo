import { useId } from "react";

import type { GridCriterion, GridObservable } from "../../lib/api/generated/model";
import { LEVEL_LABELS, LEVELS, NO_RATING, type Rating } from "../../lib/assessment";

/** Noter un critère ou un observable de la grille selon son mode : les 4 niveaux, observé ou non, ou un curseur. */
export function GridRating({
  definition,
  value,
  onChange,
  name,
}: {
  definition: GridCriterion | GridObservable;
  value: Rating;
  onChange: (rating: Rating) => void;
  /** Nom accessible du groupe, par exemple « Résultat » ou « AC21.01 : Capteur étalonné ». */
  name: string;
}) {
  const id = useId();
  const mode = definition.mode ?? "levels";

  if (mode === "scale") {
    const scale = definition.scale ?? { min: 0, max: 10, min_label: "", max_label: "" };
    const min = scale.min ?? 0;
    const max = scale.max ?? 10;
    return (
      <div role="group" aria-label={name} className="flex flex-wrap items-center gap-3 text-sm">
        {value.value === null ? (
          <button
            type="button"
            className="rounded-md border border-trait bg-white px-2 py-1 hover:border-vernis"
            onClick={() => onChange({ ...NO_RATING, value: Math.round((min + max) / 2) })}
          >
            Noter sur le curseur
          </button>
        ) : (
          <>
            <span className="text-slate-600">{scale.min_label}</span>
            <input
              type="range"
              min={min}
              max={max}
              value={value.value}
              aria-label={`${name}, de ${min} à ${max}`}
              aria-valuetext={`${value.value} sur ${max}`}
              className="w-48 accent-[var(--color-vernis)]"
              onChange={(e) => onChange({ ...NO_RATING, value: Number(e.target.value) })}
            />
            <span className="text-slate-600">{scale.max_label}</span>
            <output className="min-w-12 font-semibold tabular-nums">
              {value.value} / {max}
            </output>
            <button type="button" className="text-vernis underline underline-offset-2" onClick={() => onChange(NO_RATING)}>
              Ne pas noter
            </button>
          </>
        )}
      </div>
    );
  }

  const options: { label: string; rating: Rating }[] =
    mode === "binary"
      ? [
          { label: "Observé", rating: { ...NO_RATING, observed: true } },
          { label: "Non observé", rating: { ...NO_RATING, observed: false } },
        ]
      : LEVELS.map((level) => ({ label: LEVEL_LABELS[level], rating: { ...NO_RATING, level } }));
  const current = (r: Rating) => r.level === value.level && r.observed === value.observed;
  const descriptor = mode === "levels" && value.level ? definition.descriptors?.[value.level] : "";
  return (
    <div className="space-y-1">
      <div role="radiogroup" aria-label={name} className="flex flex-wrap gap-x-3 gap-y-1 text-sm">
        {options.map((o) => (
          <label key={o.label} className="flex items-center gap-1">
            <input type="radio" name={id} checked={current(o.rating)} onChange={() => onChange(o.rating)} />
            {o.label}
          </label>
        ))}
        <label className="flex items-center gap-1 text-slate-600">
          <input type="radio" name={id} checked={current(NO_RATING) && value.value === null} onChange={() => onChange(NO_RATING)} />
          Non évalué
        </label>
      </div>
      {descriptor && <p className="text-sm text-slate-600">{descriptor}</p>}
    </div>
  );
}
