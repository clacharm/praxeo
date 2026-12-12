import type {
  AssessmentLevelEnum,
  GridCriterion,
  GridObservable,
  PositioningValueEnum,
  RegressionDecisionEnum,
} from "./api/generated/model";

export const LEVELS: readonly AssessmentLevelEnum[] = ["nacq", "in_progress", "acquired", "exceeded"];

export const LEVEL_LABELS: Record<AssessmentLevelEnum, string> = {
  nacq: "Non acquis",
  in_progress: "En cours d'acquisition",
  acquired: "Acquis",
  exceeded: "Dépassé",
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

/** Note d'un critère ou d'un observable de la grille : un seul des trois champs est rempli, selon le mode. */
export type Rating = { level: AssessmentLevelEnum | ""; observed: boolean | null; value: number | null };
export const NO_RATING: Rating = { level: "", observed: null, value: null };

export function isRated(rating: Rating): boolean {
  return rating.level !== "" || rating.observed !== null || rating.value !== null;
}

/** La note en clair : « Acquis », « Observé », « 14 (de 0 « Hésitant » à 20 « Assuré ») ». */
export function ratingText(definition: GridCriterion | GridObservable | undefined, rating: Partial<Rating>): string {
  if (rating.level) return LEVEL_LABELS[rating.level];
  if (rating.observed === true) return "Observé";
  if (rating.observed === false) return "Non observé";
  if (rating.value === null || rating.value === undefined) return "Non évalué";
  const scale = definition?.scale;
  return scale ? `${rating.value} (de ${scale.min ?? 0} « ${scale.min_label} » à ${scale.max ?? 10} « ${scale.max_label} »)` : String(rating.value);
}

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
