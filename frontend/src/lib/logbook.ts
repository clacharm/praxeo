import type { Task, TaskStatusEnum } from "./api/generated/model";

export const COLUMNS: readonly { status: TaskStatusEnum; label: string }[] = [
  { status: "todo", label: "À faire" },
  { status: "doing", label: "En cours" },
  { status: "done", label: "Fait" },
  { status: "abandoned", label: "Piste abandonnée" },
];

export const STATUS_LABELS: Record<TaskStatusEnum, string> = Object.fromEntries(COLUMNS.map((c) => [c.status, c.label])) as Record<
  TaskStatusEnum,
  string
>;

/** Le fil principal : à faire → en cours → fait. Une piste abandonnée se reprend en « à faire ». */
const FLOW: readonly TaskStatusEnum[] = ["todo", "doing", "done"];

export function statusOf(task: Task): TaskStatusEnum {
  return task.status ?? "todo";
}

/** Tâches d'une colonne, dans leur ordre. */
export function column(tasks: readonly Task[], status: TaskStatusEnum): Task[] {
  return tasks
    .filter((t) => statusOf(t) === status)
    .sort((a, b) => (a.order ?? 0) - (b.order ?? 0) || a.created_at.localeCompare(b.created_at));
}

/** Rang à donner à une tâche posée en bas d'une colonne. */
export function nextOrder(tasks: readonly Task[], status: TaskStatusEnum): number {
  return Math.max(-1, ...column(tasks, status).map((t) => t.order ?? 0)) + 1;
}

/** Déplacements proposés depuis une colonne, pour le clavier. */
export function moves(status: TaskStatusEnum): { to: TaskStatusEnum; label: string }[] {
  if (status === "abandoned") return [{ to: "todo", label: "Reprendre" }];
  const i = FLOW.indexOf(status);
  const out: { to: TaskStatusEnum; label: string }[] = [];
  const before = FLOW[i - 1];
  const after = FLOW[i + 1];
  if (before) out.push({ to: before, label: `← ${STATUS_LABELS[before]}` });
  if (after) out.push({ to: after, label: `${STATUS_LABELS[after]} →` });
  if (status !== "done") out.push({ to: "abandoned", label: "Abandonner" });
  return out;
}

/**
 * Le tableau après avoir posé une tâche au rang « position » d'une colonne (borné), comme le fera le serveur :
 * la colonne d'arrivée est renumérotée ; les autres tâches ne bougent pas.
 */
export function place(tasks: readonly Task[], uuid: string, status: TaskStatusEnum, position: number): Task[] {
  const task = tasks.find((t) => t.uuid === uuid);
  if (!task) return [...tasks];
  const target = column(tasks, status).filter((t) => t.uuid !== uuid);
  target.splice(Math.max(0, Math.min(position, target.length)), 0, { ...task, status });
  const ranks = new Map(target.map((t, rank) => [t.uuid, { ...t, order: rank }]));
  return tasks.map((t) => ranks.get(t.uuid) ?? t);
}

/** Rang d'une tâche dans sa colonne, sans compter la tâche elle-même (pour « monter » et « descendre »). */
export function rankOf(tasks: readonly Task[], task: Task): { rank: number; size: number } {
  const items = column(tasks, statusOf(task));
  return { rank: items.findIndex((t) => t.uuid === task.uuid), size: items.length };
}

/** Initiales d'une personne, pour les pastilles « qui s'en charge » : « Manon Blanc » → « MB ». */
export function initials(person: { first_name: string; last_name: string }): string {
  return `${person.first_name.trim().charAt(0)}${person.last_name.trim().charAt(0)}`.toUpperCase();
}
