import { useV1ProgrammesRetrieve } from "../../lib/api/generated/endpoints/v1/v1";

type Props = {
  programme: string;
  value: string[];
  onChange: (value: string[]) => void;
};

/** Choix des situations professionnelles du référentiel, groupées par compétence. */
export function ProfessionalSituationPicker({ programme, value, onChange }: Props) {
  const detail = useV1ProgrammesRetrieve(programme, { query: { enabled: programme !== "" } });
  if (!programme) return <p className="text-sm text-slate-600">Choisissez d'abord un semestre.</p>;
  if (detail.isError) return <p role="alert">Impossible de charger les situations professionnelles.</p>;
  if (!detail.data) return <p role="status">Chargement des situations professionnelles…</p>;

  const competences = detail.data.competences.filter((c) => c.professional_situations.length > 0);
  if (competences.length === 0) {
    return <p className="text-sm text-slate-600">Le référentiel ne décrit encore aucune situation professionnelle.</p>;
  }
  const toggle = (uuid: string, checked: boolean) =>
    onChange(checked ? [...value, uuid] : value.filter((v) => v !== uuid));

  return (
    <div className="space-y-3">
      {competences.map((competence) => (
        <fieldset key={competence.uuid} className="rounded border border-slate-200 p-2">
          <legend className="px-1 font-semibold">
            {competence.number}. {competence.short_name}
            {competence.track && ` (${competence.track})`}
          </legend>
          {competence.professional_situations.map((sp) => (
            <label key={sp.uuid} className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                className="mt-1"
                checked={value.includes(sp.uuid)}
                onChange={(e) => toggle(sp.uuid, e.target.checked)}
              />
              <span>
                <span className="font-mono">{sp.code}</span> {sp.text}
              </span>
            </label>
          ))}
        </fieldset>
      ))}
    </div>
  );
}
