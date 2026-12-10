import type { Assessment } from "../../lib/api/generated/model";
import { CRITERIA, LEVEL_LABELS, LEVEL_STYLES, regressionStatus } from "../../lib/assessment";
import { formatDate } from "../../lib/traces";

/** Évaluation en lecture seule (publiée, ou brouillon sans droit de modifier). */
export function AssessmentView({ assessment }: { assessment: Assessment }) {
  const a = assessment;
  return (
    <div className="space-y-4 rounded border border-slate-200 p-4">
      <p className="text-sm text-slate-700">
        {a.published_at ? `Publiée le ${formatDate(a.published_at)}` : "Brouillon"}
        {a.situation && ` · ${a.situation.title}`} · {a.assessors.map((p) => `${p.first_name} ${p.last_name}`).join(", ")}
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
                  <span className={`rounded px-1.5 py-0.5 ${LEVEL_STYLES[o.level]}`}>{LEVEL_LABELS[o.level]}</span>
                  {o.regression && (
                    <span className="ml-1 text-xs text-red-800">
                      ({regressionStatus(o.regression_decision) ?? "régression"}
                      {o.regression_note && ` : ${o.regression_note}`})
                    </span>
                  )}
                </td>
                <td className="py-1 whitespace-pre-line">{o.comment || "—"}</td>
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
          <h3 className="font-semibold">Critères (formatif)</h3>
          <ul className="text-sm">
            {a.criteria.map((c) => (
              <li key={c.criterion}>
                {CRITERIA.find((k) => k.key === c.criterion)?.label} : {LEVEL_LABELS[c.level]}
                {c.comment && ` — ${c.comment}`}
              </li>
            ))}
          </ul>
        </div>
      )}
      {a.comment && <p className="whitespace-pre-line text-sm">{a.comment}</p>}
    </div>
  );
}
