import type { Semester, SituationKindEnum } from "./api/generated/model";
import { errorPayload } from "./http";

export const KIND_LABELS: Record<SituationKindEnum, string> = {
  sae: "SAÉ",
  project: "Projet",
  serious_game: "Jeu sérieux",
  internship: "Stage",
  apprenticeship: "Alternance",
  session: "Séance",
  practice_analysis: "Analyse de pratique",
  personal: "Situation personnelle",
};

/** Types qu'une équipe peut créer dans la tranche MVP. */
export const INSTITUTIONAL_KINDS = ["sae", "project", "serious_game"] as const;

/** Niveau de compétence travaillé dans un semestre : S1-S2 → 1, S3-S4 → 2, S5-S6 → 3. */
export function levelOfSemester(number: number): number {
  return Math.ceil(number / 2);
}

/** Semestre le plus récent (année, puis numéro) : celui de l'inscription en cours. */
export function latestSemester(semesters: readonly Semester[]): Semester | undefined {
  return [...semesters].sort((a, b) => b.academic_year.localeCompare(a.academic_year) || b.number - a.number)[0];
}

/** Messages d'une erreur de l'API (400 de DRF : champ → messages), à afficher tels quels. */
export function apiErrorMessages(error: unknown): string[] {
  const payload = errorPayload<Record<string, unknown> | string[]>(error);
  if (!payload || typeof payload !== "object") return ["L'enregistrement a échoué. Réessayez plus tard."];
  const values = Array.isArray(payload) ? payload : Object.values(payload);
  const messages = values.flat().filter((m): m is string => typeof m === "string");
  return messages.length > 0 ? messages : ["L'enregistrement a échoué. Réessayez plus tard."];
}
