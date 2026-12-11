import type { RosterEntry } from "./api/generated/model";

export type StudentFilter = { group: string; q: string };

export const NO_FILTER: StudentFilter = { group: "", q: "" };

/** Groupes présents dans la liste, triés. */
export function rosterGroups(roster: readonly RosterEntry[]): string[] {
  return [...new Set(roster.flatMap((r) => r.groups))].sort((a, b) => a.localeCompare(b, "fr"));
}

function folded(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase("fr");
}

/** L'étudiant passe-t-il le filtre (groupe exact, nom ou prénom contenant le texte, accents ignorés) ? */
export function matches(entry: RosterEntry, filter: StudentFilter): boolean {
  if (filter.group && !entry.groups.includes(filter.group)) return false;
  const needle = folded(filter.q.trim());
  return !needle || folded(`${entry.student.first_name} ${entry.student.last_name}`).includes(needle);
}
