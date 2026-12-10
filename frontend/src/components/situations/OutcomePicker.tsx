import { useV1ProgrammesRetrieve } from "../../lib/api/generated/endpoints/v1/v1";

type Props = {
  programme: string;
  /** Niveau proposé (année de BUT) ; les AC déjà cochés d'un autre niveau restent affichés. */
  level: number;
  value: string[];
  onChange: (value: string[]) => void;
};

/** Choix des AC visés, groupés par compétence. */
export function OutcomePicker({ programme, level, value, onChange }: Props) {
  const detail = useV1ProgrammesRetrieve(programme, { query: { enabled: programme !== "" } });
  if (!programme) return <p className="text-sm text-slate-600">Choisissez d'abord un semestre.</p>;
  if (detail.isError) return <p role="alert">Impossible de charger les AC du référentiel.</p>;
  if (!detail.data) return <p role="status">Chargement des AC…</p>;

  const toggle = (uuid: string, checked: boolean) =>
    onChange(checked ? [...value, uuid] : value.filter((v) => v !== uuid));

  return (
    <div className="space-y-3">
      {detail.data.competences.map((competence) => {
        const outcomes = competence.levels
          .flatMap((l) => l.outcomes.map((o) => ({ ...o, level: l.number })))
          .filter((o) => o.level === level || value.includes(o.uuid));
        if (outcomes.length === 0) return null;
        return (
          <fieldset key={competence.uuid} className="rounded border border-slate-200 p-2">
            <legend className="px-1 font-semibold">
              {competence.number}. {competence.short_name}
              {competence.track && ` (${competence.track})`}
            </legend>
            {outcomes.map((o) => (
              <label key={o.uuid} className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={value.includes(o.uuid)}
                  onChange={(e) => toggle(o.uuid, e.target.checked)}
                />
                <span>
                  <span className="font-mono">{o.code}</span> {o.text}
                </span>
              </label>
            ))}
          </fieldset>
        );
      })}
    </div>
  );
}
