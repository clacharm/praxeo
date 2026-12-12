import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Fragment, useId, useState, type DragEvent, type FormEvent } from "react";

import {
  getV1TasksListQueryKey,
  useV1TasksList,
  useV1TeamsOverviewRetrieve,
  useV1TracesList,
  v1TasksCreate,
  v1TasksDestroy,
  v1TasksFreezeCreate,
  v1TasksMoveCreate,
  v1TasksPartialUpdate,
} from "../../lib/api/generated/endpoints/v1/v1";
import type { PatchedTask, Task, TaskStatusEnum, TraceOwner } from "../../lib/api/generated/model";
import { COLUMNS, column, moves, nextOrder, place, rankOf, statusOf } from "../../lib/logbook";
import { apiErrorMessages } from "../../lib/situations";
import { formatDate } from "../../lib/traces";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";
import { localDay, toIso } from "../../lib/gantt";
import { Modal } from "../ui/Modal";
import { Assignees } from "./Assignees";
import { LogbookGantt } from "./LogbookGantt";

type View = "kanban" | "liste" | "gantt";
const VIEWS: readonly [View, string][] = [
  ["kanban", "Tableau"],
  ["liste", "Liste"],
  ["gantt", "Gantt"],
];

const COLUMN_STYLES: Record<TaskStatusEnum, string> = {
  todo: "border-trait bg-white",
  doing: "border-vernis/40 bg-vernis-soft",
  done: "border-trait bg-papier",
  abandoned: "border-dashed border-slate-300 bg-transparent",
};

/**
 * Carnet de suivi d'un étudiant dans une situation : ses tâches en Kanban (à faire, en cours, fait, piste abandonnée),
 * en liste ou en Gantt (prévu et réel). L'étudiant crée, déplace et planifie ses tâches ; l'équipe les lit.
 */
export function LogbookBoard({
  situation,
  student,
  editable,
  period = {},
}: {
  situation: string;
  student?: string;
  editable: boolean;
  /** Période de la situation : l'échelle du Gantt. */
  period?: { start?: string | null; end?: string | null };
}) {
  const params = student ? { situation, student } : { situation };
  const key = getV1TasksListQueryKey(params);
  const queryClient = useQueryClient();
  const tasks = useV1TasksList(params);
  // L'étudiant en équipe : les membres, pour « qui s'en charge ». L'équipe de la SAÉ lit l'équipe sur les tâches.
  const overview = useV1TeamsOverviewRetrieve({ situation }, { query: { enabled: editable, retry: false } });
  const [view, setView] = useState<View>("kanban");
  const [editing, setEditing] = useState<Task | null>(null);
  const [dragged, setDragged] = useState<string | null>(null);
  /** Où la carte tirée serait posée : colonne et rang parmi les autres cartes de la colonne. */
  const [dropAt, setDropAt] = useState<{ status: TaskStatusEnum; index: number } | null>(null);

  const replace = (task: Task) => queryClient.setQueryData<Task[]>(key, (old) => old?.map((t) => (t.uuid === task.uuid ? task : t)));
  const patch = useMutation({
    mutationFn: ({ uuid, ...fields }: PatchedTask & { uuid: string }) => v1TasksPartialUpdate(uuid, fields),
    onMutate: ({ uuid, ...fields }) => {
      // Le déplacement s'affiche tout de suite ; le serveur confirme (date de fin réelle comprise).
      const before = queryClient.getQueryData<Task[]>(key);
      queryClient.setQueryData<Task[]>(key, (old) => old?.map((t) => (t.uuid === uuid ? { ...t, ...fields } : t)));
      return { before };
    },
    onError: (_e, _v, context) => queryClient.setQueryData(key, context?.before),
    onSuccess: replace,
  });

  const placing = useMutation({
    mutationFn: ({ uuid, status, position }: { uuid: string; status: TaskStatusEnum; position: number }) =>
      v1TasksMoveCreate(uuid, { status, position }),
    onMutate: ({ uuid, status, position }) => {
      // La carte se pose tout de suite à sa place ; le serveur renvoie la colonne renumérotée (dates réelles comprises).
      const before = queryClient.getQueryData<Task[]>(key);
      queryClient.setQueryData<Task[]>(key, (old) => old && place(old, uuid, status, position));
      return { before };
    },
    onError: (_e, _v, context) => queryClient.setQueryData(key, context?.before),
    onSuccess: (placed) => {
      const byId = new Map(placed.map((t) => [t.uuid, t]));
      queryClient.setQueryData<Task[]>(key, (old) => old?.map((t) => byId.get(t.uuid) ?? t));
    },
  });

  const freeze = useMutation({
    mutationFn: () => v1TasksFreezeCreate({ situation }),
    onSuccess: (frozen) => {
      const byId = new Map(frozen.map((t) => [t.uuid, t]));
      queryClient.setQueryData<Task[]>(key, (old) => old?.map((t) => byId.get(t.uuid) ?? t));
    },
  });

  if (tasks.isError) return <p role="alert">Impossible de charger le carnet.</p>;
  if (!tasks.data) return <p role="status">Chargement du carnet…</p>;
  const all = tasks.data;
  const myTeam = overview.data?.teams.find((t) => t.uuid === overview.data?.my_team);
  const team = myTeam ?? all.find((t) => t.team)?.team ?? null;
  const members: readonly TraceOwner[] = myTeam?.members ?? [];

  const moveTo = (task: Task, status: TaskStatusEnum, position: number) => {
    const { rank } = rankOf(all, task);
    if (statusOf(task) === status && rank === position) return; // reposée à sa place
    placing.mutate({ uuid: task.uuid, status, position });
  };
  const move = (task: Task, to: TaskStatusEnum) => moveTo(task, to, column(all, to).length);
  const endDrag = () => {
    setDragged(null);
    setDropAt(null);
  };
  const drop = (to: TaskStatusEnum) => (e: DragEvent) => {
    e.preventDefault();
    const task = all.find((t) => t.uuid === (e.dataTransfer.getData("text/plain") || dragged));
    const others = column(all, to).filter((t) => t.uuid !== task?.uuid);
    const position = dropAt?.status === to ? dropAt.index : others.length;
    endDrag();
    if (task) moveTo(task, to, position);
  };
  const errors = [patch, placing].filter((m) => m.isError).flatMap((m) => apiErrorMessages(m.error));

  return (
    <section aria-labelledby="titre-carnet" className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="titre-carnet" className="text-xl font-semibold">
          Carnet de suivi
        </h2>
        <div role="group" aria-label="Affichage du carnet" className="inline-flex overflow-hidden rounded-md border border-trait text-sm">
          {VIEWS.map(([v, label]) => (
            <button
              key={v}
              type="button"
              aria-pressed={view === v}
              onClick={() => setView(v)}
              className={`px-3 py-1 ${view === v ? "bg-encre text-white" : "bg-white text-encre hover:bg-papier"}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {team && (
        <p className="max-w-3xl rounded-md border border-vernis/30 bg-vernis-soft px-3 py-2 text-sm">
          <strong>Tableau de l'équipe « {team.name} »</strong>
          {members.length > 0 && ` avec ${members.map((m) => `${m.first_name} ${m.last_name}`).join(", ")}`}.{" "}
          {editable
            ? "Chaque membre ajoute, modifie et déplace les cartes ; les pastilles disent qui s'en charge. Vos traces, votre PAÉ et votre évaluation restent les vôtres."
            : "Les cartes sont communes à l'équipe ; les pastilles disent qui s'en charge."}
        </p>
      )}
      {editable && (
        <p className="max-w-3xl text-sm text-slate-700">
          Notez ce que vous avez à faire dans la SAÉ, puis faites avancer chaque tâche. Une piste abandonnée reste visible : elle raconte aussi votre
          démarche.
        </p>
      )}
      {errors.length > 0 && (
        <p role="alert" className="text-red-800">
          {errors.join(" ")}
        </p>
      )}

      {view === "gantt" ? (
        <div className="space-y-3">
          {editable && <NewTask situation={situation} order={nextOrder(all, "todo")} listKey={key} />}
          <LogbookGantt
            tasks={all}
            period={period}
            editable={editable}
            onOpen={setEditing}
            onPlan={(t, start, end) => patch.mutate({ uuid: t.uuid, planned_start: start, planned_end: end })}
            onFreeze={editable ? () => freeze.mutate() : undefined}
            freezing={freeze.isPending}
            freezeErrors={freeze.isError ? apiErrorMessages(freeze.error) : []}
          />
        </div>
      ) : view === "kanban" ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {COLUMNS.map((c) => {
            const items = column(all, c.status);
            const others = items.filter((t) => t.uuid !== dragged);
            const line = (index: number) =>
              dropAt?.status === c.status && dropAt.index === index ? <li aria-hidden="true" className="h-1 rounded-full bg-vernis" /> : null;
            return (
              <section
                key={c.status}
                aria-label={`${c.label} (${items.length})`}
                onDragOver={
                  editable
                    ? (e) => {
                        e.preventDefault();
                        // En arrivant dans la colonne par un vide, la carte irait en bas ; sur une carte, le rang est précisé.
                        if (dropAt?.status !== c.status) setDropAt({ status: c.status, index: others.length });
                      }
                    : undefined
                }
                onDrop={editable ? drop(c.status) : undefined}
                className={`flex min-h-40 flex-col gap-2 rounded-lg border p-2.5 ${COLUMN_STYLES[c.status]}`}
              >
                <h3 className="flex items-baseline justify-between px-1 font-semibold">
                  {c.label}
                  <span className="text-sm font-normal text-slate-600">{items.length}</span>
                </h3>
                {c.status === "todo" && editable && <NewTask situation={situation} order={nextOrder(all, "todo")} listKey={key} />}
                <ul className="flex flex-col gap-2">
                  {items.map((t, rank) => {
                    const index = others.findIndex((o) => o.uuid === t.uuid);
                    return (
                      <Fragment key={t.uuid}>
                        {index >= 0 && line(index)}
                        <TaskCard
                          task={t}
                          shared={team !== null}
                          editable={editable}
                          dragging={t.uuid === dragged}
                          onOpen={() => setEditing(t)}
                          onMove={(to) => move(t, to)}
                          onUp={rank > 0 ? () => moveTo(t, c.status, rank - 1) : undefined}
                          onDown={rank < items.length - 1 ? () => moveTo(t, c.status, rank + 1) : undefined}
                          onDragStart={(e) => {
                            e.dataTransfer.setData("text/plain", t.uuid);
                            e.dataTransfer.effectAllowed = "move";
                            setDragged(t.uuid);
                          }}
                          onDragEnd={endDrag}
                          onDragOver={(e) => {
                            if (index < 0) return;
                            e.preventDefault();
                            e.stopPropagation();
                            const box = e.currentTarget.getBoundingClientRect();
                            const at = e.clientY < box.top + box.height / 2 ? index : index + 1;
                            if (dropAt?.status !== c.status || dropAt.index !== at) setDropAt({ status: c.status, index: at });
                          }}
                        />
                      </Fragment>
                    );
                  })}
                  {line(others.length)}
                </ul>
                {items.length === 0 && c.status !== "todo" && <p className="px-1 text-sm text-slate-500">Aucune tâche.</p>}
              </section>
            );
          })}
        </div>
      ) : (
        <TaskList tasks={all} editable={editable} situation={situation} listKey={key} onOpen={setEditing} />
      )}

      <Modal open={editing !== null} title={editable ? "Modifier la tâche" : "Tâche"} onClose={() => setEditing(null)}>
        {editing && (
          <TaskEditor task={editing} situation={situation} editable={editable} members={members} listKey={key} onDone={() => setEditing(null)} />
        )}
      </Modal>
    </section>
  );
}

function TaskCard({
  task: t,
  shared,
  editable,
  dragging,
  onOpen,
  onMove,
  onUp,
  onDown,
  onDragStart,
  onDragEnd,
  onDragOver,
}: {
  task: Task;
  /** Tableau d'équipe : on montre qui s'en charge. */
  shared: boolean;
  editable: boolean;
  dragging: boolean;
  onOpen: () => void;
  onMove: (to: TaskStatusEnum) => void;
  /** Absents en haut (monter) ou en bas (descendre) de la colonne. */
  onUp?: () => void;
  onDown?: () => void;
  onDragStart: (e: DragEvent) => void;
  onDragEnd: () => void;
  onDragOver: (e: DragEvent<HTMLLIElement>) => void;
}) {
  const status = statusOf(t);
  return (
    <li
      draggable={editable}
      onDragStart={editable ? onDragStart : undefined}
      onDragEnd={editable ? onDragEnd : undefined}
      onDragOver={editable ? onDragOver : undefined}
      className={`rounded-md border border-trait bg-white p-2.5 shadow-sm ${editable ? "cursor-grab active:cursor-grabbing" : ""} ${status === "abandoned" ? "opacity-75" : ""} ${dragging ? "opacity-40" : ""}`}
    >
      <div className="flex items-start justify-between gap-2">
        <button type="button" onClick={onOpen} className={`text-left font-medium hover:text-vernis ${status === "abandoned" ? "line-through decoration-slate-400" : ""}`}>
          {t.title}
        </button>
        {shared && <Assignees people={t.assignee_details} className="shrink-0" />}
      </div>
      <TaskMeta task={t} />
      {editable && (
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-sm">
          {moves(status).map((m) => (
            <button key={m.to} type="button" onClick={() => onMove(m.to)} className="text-vernis underline underline-offset-2" aria-label={`${m.label} : ${t.title}`}>
              {m.label}
            </button>
          ))}
          {onUp && (
            <button type="button" onClick={onUp} className="text-slate-600 underline underline-offset-2" aria-label={`Monter : ${t.title}`}>
              ↑ Monter
            </button>
          )}
          {onDown && (
            <button type="button" onClick={onDown} className="text-slate-600 underline underline-offset-2" aria-label={`Descendre : ${t.title}`}>
              ↓ Descendre
            </button>
          )}
        </div>
      )}
    </li>
  );
}

function TaskMeta({ task: t }: { task: Task }) {
  const parts: string[] = [];
  if (t.planned_start || t.planned_end) {
    parts.push(`prévu ${t.planned_start ? `du ${formatDate(t.planned_start)} ` : ""}${t.planned_end ? `au ${formatDate(t.planned_end)}` : ""}`.trim());
  }
  const status = statusOf(t);
  if (t.started_on && status !== "done") parts.push(`commencée le ${formatDate(t.started_on)}`);
  if (t.done_on) parts.push(`${status === "abandoned" ? "abandonnée" : "faite"} le ${formatDate(t.done_on)}`);
  if (t.trace_details.length) parts.push(`${t.trace_details.length} trace${t.trace_details.length > 1 ? "s" : ""}`);
  if (parts.length === 0) return null;
  return <p className="mt-1 text-sm text-slate-600">{parts.join(", ")}</p>;
}

function NewTask({ situation, order, listKey }: { situation: string; order: number; listKey: readonly unknown[] }) {
  const id = useId();
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const create = useMutation({
    mutationFn: () => v1TasksCreate({ situation, title: title.trim(), status: "todo", order }),
    onSuccess: (task) => {
      queryClient.setQueryData<Task[]>(listKey, (old) => [...(old ?? []), task]);
      setTitle("");
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (title.trim()) create.mutate();
  };
  return (
    <form onSubmit={submit} className="flex gap-2">
      <label htmlFor={id} className="sr-only">
        Nouvelle tâche
      </label>
      <input id={id} className={`${INPUT} min-w-0 flex-1`} placeholder="Nouvelle tâche…" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
      <button type="submit" className={BUTTON_SECONDARY} disabled={!title.trim() || create.isPending}>
        Ajouter
      </button>
      {create.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(create.error).join(" ")}
        </p>
      )}
    </form>
  );
}

function TaskList({
  tasks,
  editable,
  situation,
  listKey,
  onOpen,
}: {
  tasks: readonly Task[];
  editable: boolean;
  situation: string;
  listKey: readonly unknown[];
  onOpen: (t: Task) => void;
}) {
  return (
    <div className="space-y-4">
      {editable && <NewTask situation={situation} order={nextOrder(tasks, "todo")} listKey={listKey} />}
      {COLUMNS.map((c) => {
        const items = column(tasks, c.status);
        if (items.length === 0) return null;
        return (
          <section key={c.status} aria-label={`${c.label} (${items.length})`}>
            <h3 className="mb-1 font-semibold">
              {c.label} <span className="font-normal text-slate-600">({items.length})</span>
            </h3>
            <ul className="divide-y divide-trait rounded-md border border-trait bg-white">
              {items.map((t) => (
                <li key={t.uuid} className="px-3 py-2">
                  <button type="button" onClick={() => onOpen(t)} className="text-left font-medium hover:text-vernis">
                    {t.title}
                  </button>
                  <TaskMeta task={t} />
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      {tasks.length === 0 && <p className="text-slate-600">Aucune tâche pour l'instant.</p>}
    </div>
  );
}

function TaskEditor({
  task,
  situation,
  editable,
  members,
  listKey,
  onDone,
}: {
  task: Task;
  situation: string;
  editable: boolean;
  /** Membres de l'équipe (vide hors équipe) : qui peut se charger de la tâche. */
  members: readonly TraceOwner[];
  listKey: readonly unknown[];
  onDone: () => void;
}) {
  const id = useId();
  const queryClient = useQueryClient();
  const traces = useV1TracesList({ situation }, { query: { enabled: editable } });
  const [title, setTitle] = useState(task.title);
  const [notes, setNotes] = useState(task.notes ?? "");
  const [start, setStart] = useState(task.planned_start ?? "");
  const [end, setEnd] = useState(task.planned_end ?? "");
  const [startedOn, setStartedOn] = useState(task.started_on ?? "");
  const [doneOn, setDoneOn] = useState(task.done_on ?? "");
  const status = statusOf(task);
  const today = toIso(localDay(new Date()));
  const [linked, setLinked] = useState<string[]>(task.traces ?? task.trace_details.map((t) => t.uuid));
  const [assignees, setAssignees] = useState<string[]>(task.assignees ?? task.assignee_details.map((a) => a.uuid));
  const [confirmDelete, setConfirmDelete] = useState(false);

  const save = useMutation({
    mutationFn: () =>
      v1TasksPartialUpdate(task.uuid, {
        title: title.trim(),
        notes,
        planned_start: start || null,
        planned_end: end || null,
        traces: linked,
        ...(members.length > 0 ? { assignees } : {}),
        // Les dates réelles n'existent qu'une fois la tâche commencée (ou abandonnée).
        ...(status === "todo" ? {} : { started_on: startedOn || null }),
        ...(status === "done" || status === "abandoned" ? { done_on: doneOn || null } : {}),
      }),
    onSuccess: (saved) => {
      queryClient.setQueryData<Task[]>(listKey, (old) => old?.map((t) => (t.uuid === saved.uuid ? saved : t)));
      onDone();
    },
  });
  const remove = useMutation({
    mutationFn: () => v1TasksDestroy(task.uuid),
    onSuccess: () => {
      queryClient.setQueryData<Task[]>(listKey, (old) => old?.filter((t) => t.uuid !== task.uuid));
      onDone();
    },
  });

  if (!editable) {
    return (
      <div className="space-y-2">
        <p className="font-medium">{task.title}</p>
        <TaskMeta task={task} />
        {task.team && task.assignee_details.length > 0 && (
          <p className="text-sm">Qui s'en charge : {task.assignee_details.map((a) => `${a.first_name} ${a.last_name}`).join(", ")}</p>
        )}
        {task.notes && <p className="whitespace-pre-line">{task.notes}</p>}
        {task.trace_details.length > 0 && (
          <ul className="list-disc pl-5">
            {task.trace_details.map((t) => (
              <li key={t.uuid}>
                {t.title}
                {task.team && <span className="text-slate-600"> ({t.owner.first_name} {t.owner.last_name})</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };
  const mine = new Set(traces.data?.results.map((t) => t.uuid) ?? []);
  const theirs = traces.data ? task.trace_details.filter((t) => !mine.has(t.uuid)) : [];
  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-titre`} className="font-medium">
          Titre
        </label>
        <input id={`${id}-titre`} className={INPUT} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-notes`} className="font-medium">
          Notes
        </label>
        <textarea id={`${id}-notes`} className={INPUT} rows={3} maxLength={5000} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </div>
      <div className="flex flex-wrap gap-4">
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-debut`} className="font-medium">
            Début prévu
          </label>
          <input id={`${id}-debut`} type="date" className={INPUT} value={start} onChange={(e) => setStart(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-fin`} className="font-medium">
            Fin prévue
          </label>
          <input id={`${id}-fin`} type="date" className={INPUT} min={start || undefined} value={end} onChange={(e) => setEnd(e.target.value)} />
        </div>
      </div>
      {status !== "todo" && (
        <fieldset className="space-y-1">
          <legend className="font-medium">Dates réelles</legend>
          <p id={`${id}-reel-aide`} className="text-sm text-slate-600">
            Posées quand la tâche a changé de colonne. Corrigez-les si besoin : elles racontent votre démarche.
          </p>
          <div className="flex flex-wrap gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor={`${id}-debut-reel`}>Commencée le</label>
              <input
                id={`${id}-debut-reel`}
                type="date"
                className={INPUT}
                max={today}
                aria-describedby={`${id}-reel-aide`}
                value={startedOn}
                onChange={(e) => setStartedOn(e.target.value)}
              />
            </div>
            {(status === "done" || status === "abandoned") && (
              <div className="flex flex-col gap-1">
                <label htmlFor={`${id}-fin-reelle`}>{status === "done" ? "Faite le" : "Abandonnée le"}</label>
                <input
                  id={`${id}-fin-reelle`}
                  type="date"
                  className={INPUT}
                  min={startedOn || undefined}
                  max={today}
                  aria-describedby={`${id}-reel-aide`}
                  value={doneOn}
                  onChange={(e) => setDoneOn(e.target.value)}
                />
              </div>
            )}
          </div>
        </fieldset>
      )}
      {members.length > 0 && (
        <fieldset className="space-y-1">
          <legend className="font-medium">Qui s'en charge</legend>
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            {members.map((m) => (
              <label key={m.uuid} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={assignees.includes(m.uuid)}
                  onChange={(e) => setAssignees(e.target.checked ? [...assignees, m.uuid] : assignees.filter((u) => u !== m.uuid))}
                />
                {m.first_name} {m.last_name}
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <fieldset className="space-y-1">
        <legend className="font-medium">{members.length > 0 ? "Mes traces rattachées" : "Traces rattachées"}</legend>
        {traces.data && traces.data.results.length === 0 && <p className="text-sm text-slate-600">Aucune trace déposée dans cette situation.</p>}
        {traces.data?.results.map((tr) => (
          <label key={tr.uuid} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={linked.includes(tr.uuid)}
              onChange={(e) => setLinked(e.target.checked ? [...linked, tr.uuid] : linked.filter((u) => u !== tr.uuid))}
            />
            {tr.title}
          </label>
        ))}
        {/* Les traces des coéquipiers restent les leurs : elles s'affichent, seul leur auteur les détache. */}
        {theirs.length > 0 && (
          <p className="text-sm text-slate-700">
            Traces des coéquipiers : {theirs.map((t) => `${t.title} (${t.owner.first_name} ${t.owner.last_name})`).join(", ")}
          </p>
        )}
      </fieldset>
      {(save.isError || remove.isError) && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(save.error ?? remove.error).join(" ")}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className={BUTTON_PRIMARY} disabled={save.isPending}>
          Enregistrer
        </button>
        {confirmDelete ? (
          <>
            <span className="text-sm">Supprimer définitivement cette tâche ?</span>
            <button type="button" className="text-sm font-semibold text-red-800 underline" onClick={() => remove.mutate()} disabled={remove.isPending}>
              Oui, supprimer
            </button>
            <button type="button" className="text-sm underline" onClick={() => setConfirmDelete(false)}>
              Non
            </button>
          </>
        ) : (
          <button type="button" className="ml-auto text-sm text-red-800 underline" onClick={() => setConfirmDelete(true)}>
            Supprimer la tâche
          </button>
        )}
      </div>
    </form>
  );
}
