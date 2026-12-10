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
