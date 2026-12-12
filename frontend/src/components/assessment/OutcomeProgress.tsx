import { Link } from "react-router";

import type { PortfolioOutcome } from "../../lib/api/generated/model";
import { gap, LEVEL_LABELS, POSITIONING_LABELS, regressionStatus } from "../../lib/assessment";
import { STRENGTH_LABELS } from "../../lib/pae";
import { formatDate } from "../../lib/traces";
import { LevelGauge } from "../ui/LevelGauge";
import { PositioningPicker } from "./PositioningPicker";

/** PAÉ vivant : les traces reliées à l'AC, des plus récentes aux plus anciennes. */
/** Traces choisies pour composer une preuve, dans l'ordre du choix. */
export type TraceSelection = { chosen: readonly string[]; toggle: (trace: string) => void };

function OutcomeTraces({ outcome: o, selection }: { outcome: PortfolioOutcome; selection?: TraceSelection }) {
  if (o.traces.length === 0) return <p className="text-sm text-slate-600">Aucune trace reliée à cet AC pour l'instant.</p>;
  const label = `${o.traces.length} trace${o.traces.length > 1 ? "s" : ""} reliée${o.traces.length > 1 ? "s" : ""}`;
  return (
    <details className="text-sm" open={o.traces.length <= 3}>
      <summary className="cursor-pointer font-medium text-encre">{label}</summary>
      <ul className="mt-1 space-y-0.5 border-l-2 border-vernis-soft pl-3">
        {o.traces.map((t) => (
          <li key={t.uuid} className="flex flex-wrap items-baseline gap-x-2">
            {selection && (
              <input
                type="checkbox"
                className="translate-y-0.5 accent-vernis"
                aria-label={`Choisir « ${t.title} » pour une preuve`}
                checked={selection.chosen.includes(t.uuid)}
                onChange={() => selection.toggle(t.uuid)}
              />
            )}
            <span className="tabular-nums text-slate-600">{formatDate(t.captured_at)}</span>
            <Link to={`/traces/${t.uuid}`} className="text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis">
              {t.title}
            </Link>
            <span className="text-slate-600">{t.situation}</span>
            {t.in_proof && <span className="rounded bg-vernis-soft px-1.5 text-vernis">dans une preuve</span>}
            {t.context_status !== "done" && <span className="rounded bg-amber-50 px-1.5 text-niveau-encours ring-1 ring-amber-200">à contextualiser</span>}
          </li>
        ))}
      </ul>
    </details>
  );
}

/** Degré de preuve : quatre crans, un par preuve validée ; une preuve faible, quatre preuves fortes. */
function ProofStrength({ outcome: o }: { outcome: PortfolioOutcome }) {
  const filled = Math.min(o.validated_proof_count, 4);
  const pending = o.proof_count - o.validated_proof_count;
  return (
    <span className="flex items-center gap-2 text-sm">
      <span aria-hidden className="flex gap-0.5">
        {[0, 1, 2, 3].map((i) => (
          <span key={i} className={`h-3 w-1.5 rounded-sm ${i < filled ? "bg-vernis" : "bg-trait"}`} />
        ))}
      </span>
      <span className={o.validated_proof_count > 0 ? "text-vernis" : "text-slate-600"}>
        {o.validated_proof_count > 0
          ? `${STRENGTH_LABELS[o.strength]} (${o.validated_proof_count} validée${o.validated_proof_count > 1 ? "s" : ""})`
          : "non prouvé"}
        {pending > 0 && <span className="text-slate-600">, {pending} en cours</span>}
      </span>
    </span>
  );
}

/**
 * Un AC dans le PAÉ : traces reliées, preuves, évaluation courante, validations (lieux et dates), positionnement, écart, axes.
 * Avec ``selection``, l'étudiant coche les traces dont il fera une preuve.
 */
export function OutcomeProgress({ outcome: o, editable, selection }: { outcome: PortfolioOutcome; editable: boolean; selection?: TraceSelection }) {
  const difference = gap(o.positioning?.value, o.current?.level);
  return (
    <li className="space-y-1.5 rounded-md border border-trait bg-white p-3.5">
      <p className="flex flex-wrap items-baseline gap-2">
        <span className="font-semibold tabular-nums text-vernis">{o.code}</span>
        <span className="flex-1">{o.text}</span>
        <ProofStrength outcome={o} />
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
      <OutcomeTraces outcome={o} selection={selection} />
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
