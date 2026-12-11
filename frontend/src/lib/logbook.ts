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
