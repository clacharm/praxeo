import type { AssessmentLevelEnum, CriterionEnum, PositioningValueEnum, RegressionDecisionEnum } from "./api/generated/model";

export const LEVELS: readonly AssessmentLevelEnum[] = ["nacq", "in_progress", "acquired", "exceeded"];

export const LEVEL_LABELS: Record<AssessmentLevelEnum, string> = {
  nacq: "Non acquis",
  in_progress: "En cours d'acquisition",
  acquired: "Acquis",
  exceeded: "Dépassé",
};

export const LEVEL_STYLES: Record<AssessmentLevelEnum, string> = {
  nacq: "bg-red-100 text-red-900",
  in_progress: "bg-amber-100 text-amber-900",
  acquired: "bg-green-100 text-green-900",
  exceeded: "bg-praxeo-50 text-praxeo-700",
};

/** Axes attendus par niveau (règle par défaut ; le serveur applique celle du département). */
export const DEFAULT_AXES: Record<AssessmentLevelEnum, readonly [number, number]> = {
  nacq: [2, 3],
  in_progress: [2, 2],
  acquired: [1, 1],
  exceeded: [0, 0],
};

export function expectedAxes(level: AssessmentLevelEnum): string {
  const [low, high] = DEFAULT_AXES[level];
  return low === high ? String(low) : `${low} à ${high}`;
}

/** Critères transversaux (formatifs) et ce qu'« acquis » demande, d'après la grille multi-SAÉ. */
export const CRITERIA: readonly { key: CriterionEnum; label: string; hint: string }[] = [
  { key: "result", label: "Résultat", hint: "Livrable conforme ; écarts restants identifiés et expliqués." },
  { key: "approach", label: "Démarche", hint: "Démarche méthodique et traçable, adaptée au niveau." },
  { key: "justification", label: "Justification", hint: "Choix reliés à une exigence, un calcul ou une mesure ; une option écartée citée." },
  { key: "critical_review", label: "Retour critique", hint: "Limites analysées jusqu'à une cause plausible ; amélioration concrète proposée." },
  { key: "adaptability", label: "Capacité d'adaptation", hint: "Adapte sa démarche à un imprévu, ou explique la transposition." },
];

export const POSITIONING_LABELS: Record<PositioningValueEnum, string> = {
  not_addressed: "Non abordé",
  in_progress: "En cours d'acquisition",
  acquired: "Acquis",
};

export const POSITIONING_VALUES: readonly PositioningValueEnum[] = ["not_addressed", "in_progress", "acquired"];

/** « de Franck », « d'Andrée » : élision devant une voyelle ou un h (muet dans la plupart des prénoms). */
export function ofName(name: string): string {
  return /^[aeiouyhàâäéèêëîïôöùûüœ]/i.test(name) ? `d'${name}` : `de ${name}`;
}

/** Écart entre le positionnement de l'étudiant et l'évaluation de l'équipe. */
export function gap(positioning: PositioningValueEnum | undefined, level: AssessmentLevelEnum | undefined): string | null {
  if (!positioning || !level) return null;
  const student = { not_addressed: 0, in_progress: 1, acquired: 2 }[positioning];
  const team = { nacq: 0, in_progress: 1, acquired: 2, exceeded: 2 }[level];
  if (student === team) return null;
  return student > team ? "positionnement au-dessus de l'évaluation" : "positionnement en dessous de l'évaluation";
}

/** État d'une régression, décidée par le responsable de la compétence. */
export const REGRESSION_STATUS: Record<RegressionDecisionEnum, string> = {
  pending: "régression signalée au responsable de compétence",
  upheld: "régression maintenue par le responsable de compétence",
  overruled: "régression annulée par le responsable de compétence",
};

export function regressionStatus(decision: string | undefined): string | null {
  return decision && decision in REGRESSION_STATUS ? REGRESSION_STATUS[decision as RegressionDecisionEnum] : null;
}
