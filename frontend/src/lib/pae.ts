import type { ProofAnalysis, ProofStatusEnum } from "./api/generated/model";

/** Analyse « prouver » (questions guides par défaut de la spécification). */
export const PROVE_QUESTIONS: readonly { key: keyof ProofAnalysis; label: string; hint: string }[] = [
  {
    key: "why",
    label: "Pourquoi ce que j'ai fait est-il de qualité ?",
    hint: "Critère, mesure, composante essentielle respectée.",
  },
  {
    key: "how",
    label: "Comment m'y suis-je pris ?",
    hint: "Les choix que j'ai faits, les options que j'ai écartées.",
  },
  {
    key: "mine",
    label: "Qu'est-ce qui montre que c'est moi qui sais le faire ?",
    hint: "Ma part dans le travail, ce que je saurais refaire seul.",
  },
];

export const PROOF_STATUS_LABELS: Record<ProofStatusEnum, string> = {
  complete: "complète",
  incomplete: "incomplète",
};

export const EMPTY_ANALYSIS: ProofAnalysis = { why: "", how: "", mine: "" };

/** Ajoute la valeur à la fin de la liste, ou l'en retire : l'ordre du choix est celui de la preuve. */
export function toggle<T>(list: readonly T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

/** Déplace l'élément d'une place vers le haut (-1) ou vers le bas (+1) ; sans effet au bord. */
export function move<T>(list: readonly T[], index: number, delta: -1 | 1): T[] {
  const target = index + delta;
  if (index < 0 || index >= list.length || target < 0 || target >= list.length) return [...list];
  const next = [...list];
  const [item] = next.splice(index, 1);
  next.splice(target, 0, item as T);
  return next;
}
