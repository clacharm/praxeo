import type { PortfolioOutcome } from "../../lib/api/generated/model";
import { gap, LEVEL_LABELS, POSITIONING_LABELS, regressionStatus } from "../../lib/assessment";
import { formatDate } from "../../lib/traces";
import { LevelGauge } from "../ui/LevelGauge";
import { PositioningPicker } from "./PositioningPicker";

/** Un AC dans le PAÉ : preuves, évaluation courante, validations (lieux et dates), positionnement, écart, axes. */
export function OutcomeProgress({ outcome: o, editable }: { outcome: PortfolioOutcome; editable: boolean }) {
  const difference = gap(o.positioning?.value, o.current?.level);
  return (
    <li className="space-y-1.5 rounded-md border border-trait bg-white p-3.5">
      <p className="flex flex-wrap items-baseline gap-2">
        <span className="font-semibold tabular-nums text-vernis">{o.code}</span>
        <span className="flex-1">{o.text}</span>
        <span className={o.proof_count > 0 ? "text-green-800" : "text-slate-500"}>
          {o.proof_count} preuve{o.proof_count > 1 ? "s" : ""}
        </span>
      </p>
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span>Évaluation :</span>
        {o.current ? (
          <>
            <LevelGauge level={o.current.level} />
            <span className="text-slate-600">
              {o.current.situation ?? "hors situation"}, le {formatDate(o.current.date)}
            </span>
            {o.current.regression && <span className="text-red-800">{regressionStatus(o.current.regression_decision)}</span>}
          </>
        ) : (
          <span className="text-slate-600">pas encore évalué</span>
        )}
      </p>
      {o.validations.length > 0 && (
        <p className="text-sm">
          Validé :{" "}
          {o.validations
            .map((v) => `${v.situation ?? "hors situation"} le ${formatDate(v.date)} (${LEVEL_LABELS[v.level].toLowerCase()})`)
            .join(" ; ")}
        </p>
      )}
      <p className="flex flex-wrap items-center gap-2 text-sm">
        {editable ? (
          <PositioningPicker outcome={o.uuid} code={o.code} value={o.positioning?.value} />
        ) : (
          <span>
            Positionnement de l'étudiant : {o.positioning ? POSITIONING_LABELS[o.positioning.value] : "—"}
          </span>
        )}
        {o.positioning && (
          <span className="text-slate-600">
            ({o.positioning.situation ?? "global"}, le {formatDate(o.positioning.date)})
          </span>
        )}
        {difference && <span className="rounded bg-amber-50 px-1.5 py-0.5 text-niveau-encours ring-1 ring-amber-200">écart : {difference}</span>}
      </p>
      {o.axes.length > 0 && (
        <ul className="list-inside list-disc text-sm text-slate-700">
          {o.axes.map((axis) => (
            <li key={axis}>Axe : {axis}</li>
          ))}
        </ul>
      )}
    </li>
  );
}
