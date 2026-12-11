import type { RosterEntry } from "./api/generated/model";

/** ``group`` : "" pour tous, ``MINE`` pour les groupes que l'enseignant suit, sinon le nom d'un groupe. */
export type StudentFilter = { group: string; q: string };

export const NO_FILTER: StudentFilter = { group: "", q: "" };

export const MINE = "mes-groupes";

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

/** L'étudiant passe-t-il le filtre (groupe, ou un de mes groupes ; nom ou prénom contenant le texte, accents ignorés) ? */
export function matches(entry: RosterEntry, filter: StudentFilter, mine: readonly string[] = []): boolean {
  if (filter.group === MINE) {
    if (!entry.groups.some((g) => mine.includes(g))) return false;
  } else if (filter.group && !entry.groups.includes(filter.group)) return false;
  const needle = folded(filter.q.trim());
  return !needle || folded(`${entry.student.first_name} ${entry.student.last_name}`).includes(needle);
}

/**
 * Groupe à filtrer d'après l'adresse : absent, ce sont mes groupes s'ils comptent des étudiants de la liste,
 * sinon tous ; « tous » est explicite.
 */
export function groupFromParam(param: string | null, roster: readonly RosterEntry[], mine: readonly string[]): string {
  if (param === "tous") return "";
  if (param !== null) return param;
  return roster.some((r) => r.groups.some((g) => mine.includes(g))) ? MINE : "";
}
