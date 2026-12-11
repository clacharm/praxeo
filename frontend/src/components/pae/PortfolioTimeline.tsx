import { Link } from "react-router";

import type { AssessmentLevelEnum, PortfolioOutcome } from "../../lib/api/generated/model";
import { LEVEL_LABELS } from "../../lib/assessment";
import { monthLabel, timeline, type Milestone } from "../../lib/timeline";
import { formatDate } from "../../lib/traces";

const LEVEL_BG: Record<AssessmentLevelEnum, string> = {
  nacq: "bg-niveau-nacq",
  in_progress: "bg-niveau-encours",
  acquired: "bg-niveau-acquis",
  exceeded: "bg-niveau-depasse",
};

/**
 * Frise du PAÉ : pour chaque AC, mois par mois, les traces déposées, les évaluations et le positionnement.
 * Elle sert à la réflexivité : on voit comment chaque apprentissage s'est construit.
 */
export function PortfolioTimeline({ outcomes }: { outcomes: readonly PortfolioOutcome[] }) {
  const { months, rows } = timeline(outcomes);
  if (months.length === 0) return <p className="text-slate-600">La frise se remplira avec les premières traces reliées à un AC.</p>;
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded-md border border-trait bg-white">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">Frise du PAÉ : traces, évaluations et positionnements de chaque AC, mois par mois</caption>
          <thead>
            <tr className="border-b border-trait text-slate-600">
              <th scope="col" className="sticky left-0 bg-white px-3 py-2 text-left font-medium">
                AC
              </th>
              {months.map((m) => (
                <th key={m} scope="col" className="min-w-16 px-2 py-2 text-center font-medium capitalize">
                  {monthLabel(m)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(({ outcome, byMonth }) => (
              <tr key={outcome.uuid} className="border-b border-trait last:border-0">
                <th scope="row" className="sticky left-0 bg-white px-3 py-2 text-left font-semibold tabular-nums text-vernis" title={outcome.text}>
                  {outcome.code}
                </th>
                {months.map((m) => (
                  <td key={m} className="border-l border-trait/60 px-2 py-2">
                    <span className="flex flex-wrap items-center justify-center gap-1">
                      {(byMonth.get(m) ?? []).map((ms, i) => (
                        <Marker key={i} milestone={ms} />
                      ))}
                    </span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-600" aria-hidden="true">
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rounded-full border-2 border-vernis" /> trace
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-vernis" /> trace utilisée dans une preuve
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 bg-niveau-acquis" /> évaluation (couleur du niveau)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rotate-45 border-2 border-niveau-encours" /> positionnement
        </span>
      </p>
    </div>
  );
}

function Marker({ milestone: m }: { milestone: Milestone }) {
  const when = formatDate(m.date);
  if (m.kind === "trace") {
    const text = `${m.label}, le ${when}${m.done ? ", utilisée dans une preuve" : ""}`;
    return (
      <Link to={m.href} title={text} className={`size-3 rounded-full border-2 border-vernis hover:scale-125 ${m.done ? "bg-vernis" : "bg-white"}`}>
        <span className="sr-only">{text}</span>
      </Link>
    );
  }
  if (m.kind === "evaluation") {
    const text = `${m.label}, le ${when} : ${LEVEL_LABELS[m.level].toLowerCase()}`;
    return (
      <span title={text} className={`size-3 ${LEVEL_BG[m.level]}`}>
        <span className="sr-only">{text}</span>
      </span>
    );
  }
  const text = `${m.label}, le ${when}`;
  return (
    <span title={text} className="size-2.5 rotate-45 border-2 border-niveau-encours">
      <span className="sr-only">{text}</span>
    </span>
  );
}
