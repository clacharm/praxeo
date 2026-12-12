import { useV1GridVersionsRetrieve } from "../../lib/api/generated/endpoints/v1/v1";
import type { Assessment } from "../../lib/api/generated/model";
import { ratingText, regressionStatus } from "../../lib/assessment";
import { contentOf } from "../../lib/grids";
import { LevelGauge } from "../ui/LevelGauge";
import { formatDate } from "../../lib/traces";

/** Évaluation en lecture seule (publiée, ou brouillon sans droit de modifier). */
export function AssessmentView({ assessment }: { assessment: Assessment }) {
  const a = assessment;
  // Les libellés viennent de la version de grille de l'évaluation, telle qu'elle était.
  const version = useV1GridVersionsRetrieve(a.grid_version?.uuid ?? "", { query: { enabled: a.grid_version !== null } });
  const content = contentOf(version.data?.content);
  const criterion = (key: string) => content.criteria.find((c) => c.key === key);
  const observable = (code: string, key: string) =>
    content.observables.find((g) => g.outcome === code)?.criteria.find((c) => c.key === key);
  return (
    <div className="space-y-4 rounded border border-slate-200 p-4">
      <p className="text-sm text-slate-700">
        {a.published_at ? `Publiée le ${formatDate(a.published_at)}` : "Brouillon"}
        {a.situation && ` · ${a.situation.title}`} · {a.assessors.map((p) => `${p.first_name} ${p.last_name}`).join(", ")}
        {a.grid_version && (
          <span className="block">
            Grille « {a.grid_version.title} », version {a.grid_version.number}
          </span>
        )}
      </p>
      {a.outcomes.length > 0 && (
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Apprentissages critiques évalués</caption>
          <thead>
            <tr>
              <th className="pr-3">AC</th>
              <th className="pr-3">Niveau</th>
              <th>Commentaire</th>
            </tr>
          </thead>
          <tbody>
            {a.outcomes.map((o) => (
              <tr key={o.outcome.uuid} className="border-t border-slate-200 align-top">
                <td className="py-1 pr-3" title={o.outcome.text}>
                  {o.outcome.code}
                </td>
                <td className="py-1 pr-3">
                  <LevelGauge level={o.level} />
                  {o.regression && (
                    <span className="ml-1 text-xs text-red-800">
                      ({regressionStatus(o.regression_decision) ?? "régression"}
                      {o.regression_note && ` : ${o.regression_note}`})
                    </span>
                  )}
                </td>
                <td className="py-1">
                  <span className="whitespace-pre-line">{o.comment || "—"}</span>
                  {o.observations.length > 0 && (
                    <ul aria-label={`Observables de ${o.outcome.code}`} className="mt-1 text-xs text-slate-700">
                      {o.observations.map((x) => {
                        const definition = observable(o.outcome.code, x.key);
                        return (
                          <li key={x.key}>
                            {definition?.label ?? x.key} : {ratingText(definition, x)}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {a.axes.length > 0 && (
        <div>
          <h3 className="font-semibold">Axes d'amélioration</h3>
          <ul className="list-inside list-disc text-sm">
            {a.axes.map((x) => (
              <li key={x.id}>
                {x.text} <span className="text-slate-600">({x.outcomes.join(", ")})</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {a.criteria.length > 0 && (
        <div>
          <h3 className="font-semibold">Critères de la grille (formatif)</h3>
          <ul className="text-sm">
            {a.criteria.map((c) => (
              <li key={c.criterion}>
                {criterion(c.criterion)?.label ?? c.criterion} : {ratingText(criterion(c.criterion), c)}
                {c.comment && ` (${c.comment})`}
              </li>
            ))}
          </ul>
        </div>
      )}
      {a.comment && <p className="whitespace-pre-line text-sm">{a.comment}</p>}
    </div>
  );
}
