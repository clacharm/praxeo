import type { Task } from "./api/generated/model";
import { statusOf } from "./logbook";

/**
 * Calculs du Gantt du carnet, en jours entiers comptés depuis le 1er janvier 1970.
 * Les dates ISO (« 2026-10-13 ») sont lues en UTC : pas de décalage d'heure d'été entre deux jours.
 */
const MS_PER_DAY = 86_400_000;

export function toDay(iso: string): number {
  return Math.round(Date.parse(iso.slice(0, 10)) / MS_PER_DAY);
}

export function toIso(day: number): string {
  return new Date(day * MS_PER_DAY).toISOString().slice(0, 10);
}

/** Le jour local d'une date (aujourd'hui, ou l'horodatage de dépôt d'une trace). */
export function localDay(date: Date): number {
  return Math.round(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / MS_PER_DAY);
}

/** Jour de la semaine, lundi = 0. Le 1er janvier 1970 était un jeudi. */
function weekday(day: number): number {
  return (((day + 3) % 7) + 7) % 7;
}

export type Range = { start: number; end: number }; // bornes incluses

/** Dates d'une tâche qui comptent pour l'échelle. */
function taskDays(t: Task): number[] {
  return [t.planned_start, t.planned_end, t.started_on, t.done_on, t.baseline_start, t.baseline_end]
    .filter((d): d is string => !!d)
    .map(toDay);
}

/**
 * L'échelle : la période de la situation, élargie aux dates des tâches et à aujourd'hui,
 * calée du lundi au dimanche. Sans aucune date, quatre semaines autour d'aujourd'hui.
 */
export function timeline(tasks: readonly Task[], period: { start?: string | null; end?: string | null }, today: number): Range {
  const days = tasks.flatMap(taskDays);
  if (period.start) days.push(toDay(period.start));
  if (period.end) days.push(toDay(period.end));
  const anchored = days.length > 0;
  days.push(today);
  let start = Math.min(...days);
  let end = Math.max(...days);
  if (!anchored) {
    start = today - 7;
    end = today + 20;
  }
  start -= weekday(start);
  end += 6 - weekday(end);
  return { start, end };
}

/** Position d'un intervalle de jours (bornes incluses), en pourcentage de l'échelle. */
export function span(range: Range, from: number, to: number): { left: number; width: number } {
  const total = range.end - range.start + 1;
  return { left: ((from - range.start) / total) * 100, width: ((to - from + 1) / total) * 100 };
}

/** Position d'un jour : son milieu, en pourcentage. */
export function at(range: Range, day: number): number {
  return ((day - range.start + 0.5) / (range.end - range.start + 1)) * 100;
}

/** Les lundis de l'échelle, pour le quadrillage. */
export function mondays(range: Range): number[] {
  const out: number[] = [];
  for (let d = range.start + ((7 - weekday(range.start)) % 7); d <= range.end; d += 7) out.push(d);
  return out;
}

const MONTH = new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric", timeZone: "UTC" });

/** Les mois couverts par l'échelle, chacun avec sa portion. */
export function months(range: Range): { label: string; from: number; to: number }[] {
  const out: { label: string; from: number; to: number }[] = [];
  let from = range.start;
  while (from <= range.end) {
    const d = new Date(from * MS_PER_DAY);
    const next = Math.round(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1) / MS_PER_DAY);
    const to = Math.min(next - 1, range.end);
    out.push({ label: MONTH.format(d), from, to });
    from = to + 1;
  }
  return out;
}

/** Ce que l'étudiant a réellement fait : du début réel à la fin réelle, ou jusqu'à aujourd'hui si la tâche est en cours. */
export function actual(t: Task, today: number): { from: number; to: number; open: boolean } | null {
  const status = statusOf(t);
  if (status === "todo") return null;
  const start = t.started_on ? toDay(t.started_on) : null;
  const end = t.done_on ? toDay(t.done_on) : null;
  if (status === "doing") return start === null ? null : { from: start, to: Math.max(start, today), open: true };
  if (end === null) return null;
  return { from: start ?? end, to: end, open: false };
}

/**
 * Retard sur la fin attendue, en jours : celle du planning initial s'il a été figé, sinon la fin prévue.
 * Une tâche finie après elle, ou une tâche pas finie dont elle est passée. 0 sinon, et pour une piste abandonnée.
 */
export function slip(t: Task, today: number): number {
  const expected = t.baseline_end ?? t.planned_end;
  if (!expected) return 0;
  const status = statusOf(t);
  const planned = toDay(expected);
  if (status === "done" && t.done_on) return Math.max(0, toDay(t.done_on) - planned);
  if (status === "todo" || status === "doing") return Math.max(0, today - planned);
  return 0;
}

/** Ordre des lignes : par début (prévu, sinon réel), les tâches sans date à part. */
export function rows(tasks: readonly Task[]): { dated: Task[]; undated: Task[] } {
  const first = (t: Task) => {
    const d = t.planned_start ?? t.started_on ?? t.planned_end ?? t.done_on;
    return d ? toDay(d) : null;
  };
  const dated = tasks.filter((t) => first(t) !== null);
  dated.sort((a, b) => (first(a) ?? 0) - (first(b) ?? 0) || a.created_at.localeCompare(b.created_at));
  return { dated, undated: tasks.filter((t) => first(t) === null) };
}

export type DragMode = "move" | "start" | "end";

/** Le prévu après un glissement de `delta` jours : la barre entière, ou l'un de ses bords (jamais retournée). */
export function dragPlan(plan: { start: number; end: number }, delta: number, mode: DragMode): { start: number; end: number } {
  if (mode === "move") return { start: plan.start + delta, end: plan.end + delta };
  if (mode === "start") return { start: Math.min(plan.start + delta, plan.end), end: plan.end };
  return { start: plan.start, end: Math.max(plan.end + delta, plan.start) };
}

/** Le prévu d'une tâche en jours : une borne seule vaut pour les deux. */
export function planOf(t: Task): { start: number; end: number } | null {
  const start = t.planned_start ? toDay(t.planned_start) : null;
  const end = t.planned_end ? toDay(t.planned_end) : null;
  if (start === null && end === null) return null;
  return { start: start ?? (end as number), end: end ?? (start as number) };
}

/** Le planning initial d'une tâche, s'il a été figé avec des dates. */
export function baselineOf(t: Task): { start: number; end: number } | null {
  return planOf({ ...t, planned_start: t.baseline_start, planned_end: t.baseline_end });
}

/** Quand l'étudiant a figé son planning initial (la première tâche figée), ou null. */
export function frozenAt(tasks: readonly Task[]): string | null {
  const dates = tasks.map((t) => t.baseline_frozen_at).filter((d): d is string => !!d);
  return dates.length ? dates.reduce((a, b) => (a < b ? a : b)) : null;
}

/** Durée lisible : « 1 jour », « 5 jours ». */
export function days(n: number): string {
  return `${n} jour${n > 1 ? "s" : ""}`;
}
