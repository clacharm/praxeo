import type {
  Grid,
  GridContent,
  GridCriterion,
  GridDescriptors,
  GridDimension,
  GridExpected,
  GridModeEnum,
  GridObservable,
  GridScale,
  Role,
  Situation,
} from "./api/generated/model";
import { LEVEL_LABELS } from "./assessment";
import { errorPayload } from "./http";

export const MODE_LABELS: Record<GridModeEnum, string> = {
  binary: "Observé ou non",
  levels: "Les 4 niveaux",
  scale: "Curseur",
};

export const BLOCK_LABELS = { transversal: "Transversal", specific: "Propre à la SAÉ" } as const;

export const DESCRIPTOR_KEYS = ["nacq", "in_progress", "acquired", "exceeded"] as const;
export const EXPECTED_KEYS = ["level_1", "level_2", "level_3"] as const;
export const EXPECTED_LABELS: Record<(typeof EXPECTED_KEYS)[number], string> = {
  level_1: "Niveau 1",
  level_2: "Niveau 2",
  level_3: "Niveau 3",
};
export const MAX_SPECIFIC = 3;

/** Contenu complet (les listes absentes deviennent vides). */
export function contentOf(content: GridContent | undefined): Required<GridContent> {
  return { criteria: content?.criteria ?? [], dimensions: content?.dimensions ?? [], observables: content?.observables ?? [] };
}

/** Clé stable d'un nouvel élément, tirée de son libellé et unique parmi ``taken``. */
export function newKey(label: string, taken: readonly string[]): string {
  const base =
    label
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 32) || "critere";
  let key = base;
  for (let n = 2; taken.includes(key); n += 1) key = `${base}-${n}`;
  return key;
}

/** Numéro de la dernière version publiée. */
export function currentNumber(grid: Grid): number | undefined {
  return grid.versions.find((v) => v.uuid === grid.current_version)?.number;
}

const SITUATION_TEAM = new Set(["situation_lead", "situation_teacher"]);
const MANAGERS = new Set(["director", "admin"]);

/** On dérive une grille pour une SAÉ dont on est l'équipe ; le directeur et l'administrateur, pour toutes. */
export function canDeriveFor(roles: readonly Role[], situation: Situation): boolean {
  return roles.some(
    (r) =>
      (MANAGERS.has(r.role) && r.department === situation.department) ||
      (SITUATION_TEAM.has(r.role) && r.scope_type === "situation" && r.scope_id === situation.uuid),
  );
}

/** Peut créer une grille dans un département : tout rôle d'enseignement en vigueur (pas l'animateur, ni le jury). */
export function authorDepartments(roles: readonly Role[]): Set<string> {
  const authors = new Set(["admin", "director", "situation_lead", "situation_teacher", "competence_lead", "pae_referent", "ppp_teacher"]);
  return new Set(roles.filter((r) => authors.has(r.role)).map((r) => r.department));
}

export type ChangeKind = "added" | "removed" | "changed";
export interface Change {
  kind: ChangeKind;
  /** Ce qui change : « Critère Résultat », « Dimension Preuve », « AC11.01 », « Ordre des critères ». */
  subject: string;
  details: string[];
}

function same(a: unknown, b: unknown): boolean {
  return JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
}

function descriptorChanges(before: GridDescriptors | undefined, after: GridDescriptors | undefined): string[] {
  return DESCRIPTOR_KEYS.filter((k) => (before?.[k] ?? "") !== (after?.[k] ?? "")).map((k) => `descripteur « ${LEVEL_LABELS[k]} »`);
}

function expectedChanges(before: GridExpected | undefined, after: GridExpected | undefined): string[] {
  return EXPECTED_KEYS.filter((k) => (before?.[k] ?? "") !== (after?.[k] ?? "")).map((k) => `attendu ${EXPECTED_LABELS[k].toLowerCase()}`);
}

function scaleText(scale: GridScale | null | undefined): string {
  return scale ? `${scale.min ?? 0} « ${scale.min_label} » à ${scale.max ?? 10} « ${scale.max_label} »` : "";
}

function ratedChanges(before: GridObservable | GridCriterion, after: GridObservable | GridCriterion): string[] {
  const details: string[] = [];
  if (before.label !== after.label) details.push(`renommé « ${after.label} » (était « ${before.label} »)`);
  if ((before.mode ?? "levels") !== (after.mode ?? "levels"))
    details.push(`notation : ${MODE_LABELS[after.mode ?? "levels"]} (était ${MODE_LABELS[before.mode ?? "levels"].toLowerCase()})`);
  else if (!same(before.scale, after.scale)) details.push(`curseur : ${scaleText(after.scale)}`);
  return [...details, ...descriptorChanges(before.descriptors, after.descriptors)];
}

function criterionChanges(before: GridCriterion, after: GridCriterion): string[] {
  const details = ratedChanges(before, after);
  if ((before.question ?? "") !== (after.question ?? "")) details.splice(1, 0, "question");
  if ((before.block ?? "transversal") !== (after.block ?? "transversal"))
    details.push(after.block === "specific" ? "devient propre à la SAÉ" : "devient transversal");
  return [...details, ...expectedChanges(before.expected, after.expected)];
}

function dimensionChanges(before: GridDimension, after: GridDimension): string[] {
  const details: string[] = [];
  if (before.label !== after.label) details.push(`renommée « ${after.label} » (était « ${before.label} »)`);
  if ((before.question ?? "") !== (after.question ?? "")) details.push("question");
  return [...details, ...descriptorChanges(before.descriptors, after.descriptors)];
}

/** Compare deux listes d'éléments à clé stable : ajouts, retraits, modifications, puis l'ordre. */
function compare<T extends { key: string; label: string }>(
  name: { of: (label: string) => string; order: string },
  before: readonly T[],
  after: readonly T[],
  detailsOf: (a: T, b: T) => string[],
): Change[] {
  const changes: Change[] = [];
  const old = new Map(before.map((item) => [item.key, item]));
  const now = new Set(after.map((item) => item.key));
  for (const item of after) {
    const previous = old.get(item.key);
    if (!previous) changes.push({ kind: "added", subject: name.of(item.label), details: [] });
    else {
      const details = detailsOf(previous, item);
      if (details.length > 0) changes.push({ kind: "changed", subject: name.of(previous.label), details });
    }
  }
  for (const item of before) if (!now.has(item.key)) changes.push({ kind: "removed", subject: name.of(item.label), details: [] });
  const kept = before.filter((item) => now.has(item.key)).map((item) => item.key);
  const keptAfter = after.filter((item) => old.has(item.key)).map((item) => item.key);
  if (!same(kept, keptAfter)) changes.push({ kind: "changed", subject: name.order, details: [] });
  return changes;
}

/** Ce qui change d'une version à la suivante, en phrases courtes, critère par critère. */
export function diffVersions(previous: GridContent, next: GridContent): Change[] {
  const a = contentOf(previous);
  const b = contentOf(next);
  const changes = [
    ...compare({ of: (l) => `Critère ${l}`, order: "Ordre des critères" }, a.criteria, b.criteria, criterionChanges),
    ...compare({ of: (l) => `Dimension ${l}`, order: "Ordre des dimensions" }, a.dimensions, b.dimensions, dimensionChanges),
  ];
  const oldGroups = new Map(a.observables.map((g) => [g.outcome, g]));
  const newGroups = new Set(b.observables.map((g) => g.outcome));
  for (const group of b.observables) {
    const previousGroup = oldGroups.get(group.outcome);
    if (!previousGroup) {
      changes.push({ kind: "added", subject: group.outcome, details: group.criteria.map((c) => `observable « ${c.label} »`) });
      continue;
    }
    const inner = compare({ of: (l) => `observable « ${l} »`, order: "ordre des observables" }, previousGroup.criteria, group.criteria, ratedChanges);
    if (inner.length > 0) {
      const verb: Record<ChangeKind, string> = { added: " ajouté", removed: " retiré", changed: "" };
      const details = inner.map((c) => `${c.subject}${verb[c.kind]}${c.details.length ? ` : ${c.details.join(", ")}` : ""}`);
      changes.push({ kind: "changed", subject: group.outcome, details });
    }
  }
  for (const group of a.observables) if (!newGroups.has(group.outcome)) changes.push({ kind: "removed", subject: group.outcome, details: [] });
  return changes;
}

function flatten(payload: unknown): string[] {
  if (typeof payload === "string") return [payload];
  if (Array.isArray(payload)) return payload.flatMap(flatten);
  if (payload && typeof payload === "object") return Object.values(payload).flatMap(flatten);
  return [];
}

/** Messages d'erreur de l'API, y compris ceux du contenu (imbriqués critère par critère). */
export function gridErrorMessages(error: unknown): string[] {
  const messages = flatten(errorPayload(error));
  return messages.length > 0 ? messages : ["L'enregistrement a échoué. Réessayez plus tard."];
}
