import type { FinalPortfolioStateEnum, FinalRosterEntryStatusEnum } from "./api/generated/model";

export const STATE_LABELS: Record<FinalPortfolioStateEnum | FinalRosterEntryStatusEnum, string> = {
  not_started: "Pas commencé",
  draft: "En cours",
  submitted: "Remis",
};

/** « 15/01/2027 à 23:59 » */
export function formatDeadline(iso: string): string {
  const d = new Date(iso);
  return `${d.toLocaleDateString("fr-FR")} à ${d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
}

/** Une date du sélecteur (AAAA-MM-JJ) devient une échéance en fin de journée, heure locale. */
export function endOfDay(day: string): string {
  return new Date(`${day}T23:59:00`).toISOString();
}
