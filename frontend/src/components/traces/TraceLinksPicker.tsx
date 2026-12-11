import { useV1PortfoliosList, useV1ProgrammesRetrieve, useV1SemestersList } from "../../lib/api/generated/endpoints/v1/v1";
import type { Competence } from "../../lib/api/generated/model";
import { latestSemester } from "../../lib/situations";
import type { TraceLinks } from "../../lib/traces";


function toggled<T>(list: readonly T[], value: T, checked: boolean): T[] {
  return checked ? [...list, value] : list.filter((v) => v !== value);
}

/** Compétences du PAÉ de l'étudiant connecté, avec leurs AC jusqu'au niveau ouvert. */
function useOpenCompetences(): { competences: Competence[] | undefined; error: boolean } {
  const semesters = useV1SemestersList();
  const portfolios = useV1PortfoliosList();
  const programme = latestSemester(semesters.data?.results ?? [])?.programme ?? "";
  const detail = useV1ProgrammesRetrieve(programme, { query: { enabled: programme !== "" } });
  const error = semesters.isError || portfolios.isError || detail.isError;
  if (!portfolios.data || !detail.data) return { competences: undefined, error };
  const levels = new Map(portfolios.data.results.map((p) => [p.competence.uuid, p.level]));
  const competences = detail.data.competences
    .filter((c) => levels.has(c.uuid))
    .map((c) => ({ ...c, levels: c.levels.filter((l) => l.number <= (levels.get(c.uuid) ?? 0)) }));
  return { competences, error };
}

/** « Ce que cette trace montre » : AC, CE et situations professionnelles des compétences de son PAÉ. */
export function TraceLinksPicker({ value, onChange }: { value: TraceLinks; onChange: (value: TraceLinks) => void }) {
  const { competences, error } = useOpenCompetences();
  if (error) return <p role="alert">Impossible de charger les compétences de votre PAÉ.</p>;
  if (!competences) return <p role="status">Chargement des compétences…</p>;
  if (competences.length === 0) return <p className="text-sm text-slate-600">Aucune compétence ouverte pour l'instant.</p>;

  return (
    <div className="space-y-2">
      {competences.map((c) => {
        const chosen =
          c.levels.flatMap((l) => l.outcomes).filter((o) => value.outcomes.includes(o.uuid)).length +
          c.components.filter((ce) => value.components.includes(ce.id)).length +
          c.professional_situations.filter((sp) => value.professional_situations.includes(sp.uuid)).length;
        return (
          <details key={c.uuid} open={chosen > 0} className="rounded border border-slate-200 p-2 text-sm">
            <summary className="cursor-pointer font-semibold">
              {c.number}. {c.short_name}
              {chosen > 0 && <span className="ml-2 font-normal text-slate-600">({chosen} choisi{chosen > 1 ? "s" : ""})</span>}
            </summary>
            <fieldset className="mt-2">
              <legend className="font-medium">Apprentissages critiques ({c.short_name})</legend>
              {c.levels.flatMap((l) =>
                l.outcomes.map((o) => (
                  <label key={o.uuid} className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      className="mt-1"
                      checked={value.outcomes.includes(o.uuid)}
                      onChange={(e) => onChange({ ...value, outcomes: toggled(value.outcomes, o.uuid, e.target.checked) })}
                    />
                    <span>
                      <span className="font-mono">{o.code}</span> {o.text}
                    </span>
                  </label>
                )),
              )}
            </fieldset>
            {c.components.length > 0 && (
              <fieldset className="mt-2">
                <legend className="font-medium">Composantes essentielles ({c.short_name})</legend>
                {c.components.map((ce) => (
                  <label key={ce.id} className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      className="mt-1"
                      checked={value.components.includes(ce.id)}
                      onChange={(e) => onChange({ ...value, components: toggled(value.components, ce.id, e.target.checked) })}
                    />
                    <span>
                      <span className="font-mono">{ce.code}</span> {ce.text}
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
            {c.professional_situations.length > 0 && (
              <fieldset className="mt-2">
                <legend className="font-medium">Situations professionnelles ({c.short_name})</legend>
                {c.professional_situations.map((sp) => (
                  <label key={sp.uuid} className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      className="mt-1"
                      checked={value.professional_situations.includes(sp.uuid)}
                      onChange={(e) =>
                        onChange({
                          ...value,
                          professional_situations: toggled(value.professional_situations, sp.uuid, e.target.checked),
                        })
                      }
                    />
                    <span>
                      <span className="font-mono">{sp.code}</span> {sp.text}
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
          </details>
        );
      })}
    </div>
  );
}
