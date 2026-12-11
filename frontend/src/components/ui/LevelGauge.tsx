import type { AssessmentLevelEnum } from "../../lib/api/generated/model";
import { LEVEL_LABELS, LEVELS } from "../../lib/assessment";

const FILL: Record<AssessmentLevelEnum, string> = {
  nacq: "bg-niveau-nacq",
  in_progress: "bg-niveau-encours",
  acquired: "bg-niveau-acquis",
  exceeded: "bg-niveau-depasse",
};
const TEXT: Record<AssessmentLevelEnum, string> = {
  nacq: "text-niveau-nacq",
  in_progress: "text-niveau-encours",
  acquired: "text-niveau-acquis",
  exceeded: "text-niveau-depasse",
};

/** Jauge à quatre crans, du non acquis au dépassé : on lit d'un coup d'œil où en est l'AC. */
export function LevelGauge({ level }: { level: AssessmentLevelEnum }) {
  const rank = LEVELS.indexOf(level);
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <span aria-hidden="true" className="inline-flex gap-0.5">
        {LEVELS.map((step, i) => (
          <span key={step} className={`h-2.5 w-3.5 rounded-sm ${i <= rank ? FILL[level] : "bg-trait"}`} />
        ))}
      </span>
      <span className={`text-sm font-semibold ${TEXT[level]}`}>{LEVEL_LABELS[level]}</span>
    </span>
  );
}
