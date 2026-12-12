import { useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { Link } from "react-router";

import type { Task, TaskStatusEnum } from "../../lib/api/generated/model";
import {
  actual,
  at,
  baselineOf,
  dragPlan,
  days,
  frozenAt,
  localDay,
  mondays,
  months,
  planOf,
  rows,
  slip,
  span,
  timeline,
  toIso,
  type DragMode,
  type Range,
} from "../../lib/gantt";
import { STATUS_LABELS, statusOf } from "../../lib/logbook";
import { formatDate } from "../../lib/traces";
import { Assignees } from "./Assignees";

/** Largeur minimale d'un jour : l'échelle remplit la largeur disponible, et défile sur un écran étroit. */
const DAY_PX = 6;

const DAY_LABEL = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", timeZone: "UTC" });
const dayLabel = (day: number) => DAY_LABEL.format(new Date(toIso(day)));

const ACTUAL_STYLES: Record<Exclude<TaskStatusEnum, "todo">, string> = {
  doing: "bg-vernis/75",
  done: "bg-vernis",
  abandoned: "border border-slate-400 bg-[repeating-linear-gradient(135deg,var(--color-slate-300)_0_3px,transparent_3px_6px)]",
};

type Drag = { uuid: string; mode: DragMode; x: number; perDay: number; plan: { start: number; end: number }; delta: number };

/**
 * Le carnet en Gantt : une ligne par tâche, le prévu en barre claire et le réel en barre pleine, les traces posées
 * à leur date de dépôt. L'étudiant glisse ou étire la barre prévue ; au clavier, il passe par la fenêtre de la tâche.
 */
export function LogbookGantt({
  tasks,
  period,
  editable,
  onOpen,
  onPlan,
  onFreeze,
  freezing = false,
  freezeErrors = [],
  today = localDay(new Date()),
}: {
  tasks: readonly Task[];
  period: { start?: string | null; end?: string | null };
  editable: boolean;
  onOpen: (t: Task) => void;
  onPlan: (t: Task, start: string, end: string) => void;
  /** Figer le planning initial (l'étudiant, une fois par situation). */
  onFreeze?: () => void;
  freezing?: boolean;
  freezeErrors?: string[];
  today?: number;
}) {
  const frozen = frozenAt(tasks);
  const range = timeline(tasks, period, today);
  const { dated, undated } = rows(tasks);
  const width = (range.end - range.start + 1) * DAY_PX;
  const [drag, setDrag] = useState<Drag | null>(null);
  const moved = useRef(false);

  const grab = (t: Task, mode: DragMode, plan: { start: number; end: number }) => (e: ReactPointerEvent<HTMLElement>) => {
    if (!editable || e.button !== 0) return;
    e.stopPropagation();
    e.currentTarget.setPointerCapture?.(e.pointerId);
    moved.current = false;
    // Largeur réelle d'un jour à l'écran : celle de la ligne, rapportée au nombre de jours.
    const lane = e.currentTarget.closest("[data-lane]")?.getBoundingClientRect().width ?? 0;
    const perDay = lane > 0 ? lane / (range.end - range.start + 1) : DAY_PX;
    setDrag({ uuid: t.uuid, mode, x: e.clientX, perDay, plan, delta: 0 });
  };
  const follow = (e: ReactPointerEvent<HTMLElement>) => {
    if (!drag) return;
    const delta = Math.round((e.clientX - drag.x) / drag.perDay);
    if (delta !== drag.delta) {
      moved.current = true;
      setDrag({ ...drag, delta });
    }
  };
  const release = (t: Task) => (e: ReactPointerEvent<HTMLElement>) => {
    if (!drag) return;
    // La position du lâcher fait foi : le navigateur n'envoie pas toujours un dernier déplacement.
    const delta = e.type === "pointerup" ? Math.round((e.clientX - drag.x) / drag.perDay) : drag.delta;
    const next = dragPlan(drag.plan, delta, drag.mode);
    setDrag(null);
    if (delta !== 0) {
      moved.current = true;
      onPlan(t, toIso(next.start), toIso(next.end));
    }
  };

  return (
    <div className="space-y-3">
      {editable && (
        <p className="max-w-3xl text-sm text-slate-700">
          Glissez une barre claire pour déplacer le prévu, ou étirez-la par un bord. Ouvrez une tâche pour saisir ses dates au clavier, corriger ses dates
          réelles ou y rattacher des traces.
        </p>
      )}
      <FreezePanel frozen={frozen} editable={editable} hasTasks={tasks.length > 0} onFreeze={onFreeze} freezing={freezing} errors={freezeErrors} />
      <Legend frozen={frozen !== null} />
      {dated.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-trait bg-white">
          <div className="grid" style={{ gridTemplateColumns: `minmax(11rem, 15rem) minmax(${width}px, 1fr)` }}>
            <div className="sticky left-0 z-20 border-b border-r border-trait bg-white" />
            <Scale range={range} today={today} />
            <ul className="contents">
              {dated.map((t) => {
                const preview = drag?.uuid === t.uuid ? dragPlan(drag.plan, drag.delta, drag.mode) : null;
                return (
                  <GanttRow
                    key={t.uuid}
                    task={t}
                    range={range}
                    today={today}
                    editable={editable}
                    plan={preview ?? planOf(t)}
                    planFrozen={frozen !== null}
                    dragging={preview !== null}
                    onOpen={() => {
                      if (!moved.current) onOpen(t);
                      moved.current = false;
                    }}
                    grab={(mode, plan) => grab(t, mode, plan)}
                    follow={follow}
                    release={release(t)}
                  />
                );
              })}
            </ul>
          </div>
        </div>
      )}
      {undated.length > 0 && (
        <section aria-labelledby="titre-sans-dates" className="rounded-lg border border-dashed border-trait p-3">
          <h3 id="titre-sans-dates" className="font-semibold">
            Sans dates <span className="font-normal text-slate-600">({undated.length})</span>
          </h3>
          {editable && <p className="text-sm text-slate-700">Ouvrez une tâche pour lui donner un début et une fin prévus : elle prendra place dans le Gantt.</p>}
          <ul className="mt-1 flex flex-wrap gap-2">
            {undated.map((t) => (
              <li key={t.uuid}>
                <button type="button" onClick={() => onOpen(t)} className="rounded-md border border-trait bg-white px-2 py-1 text-left hover:border-vernis">
                  {t.title}
                  {editable && <span className="ml-2 text-sm text-vernis underline">Planifier</span>}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {tasks.length === 0 && <p className="text-slate-600">Aucune tâche pour l'instant.</p>}
    </div>
  );
}

/** Le planning initial : l'étudiant le fige une fois ; ensuite, le Gantt mesure les glissements par rapport à lui. */
function FreezePanel({
  frozen,
  editable,
  hasTasks,
  onFreeze,
  freezing,
  errors,
}: {
  frozen: string | null;
  editable: boolean;
  hasTasks: boolean;
  onFreeze?: () => void;
  freezing: boolean;
  errors: string[];
}) {
  const [confirming, setConfirming] = useState(false);
  if (frozen) {
    return (
      <p className="max-w-3xl text-sm text-slate-700">
        Planning initial figé le {formatDate(frozen)} : le trait sombre au-dessus de chaque tâche le rappelle, et les écarts (« +N j ») se mesurent par
        rapport à lui.
      </p>
    );
  }
  if (!editable || !hasTasks || !onFreeze) return null;
  return (
    <div className="max-w-3xl space-y-2 rounded-md border border-trait bg-papier p-3 text-sm">
      <p>Quand votre planning est prêt, figez-le : vous pourrez toujours replanifier, mais le Gantt gardera ce planning initial et montrera vos glissements.</p>
      {confirming ? (
        <div className="flex flex-wrap items-center gap-3">
          <span>Le planning initial ne pourra plus être modifié. Le figer maintenant ?</span>
          <button
            type="button"
            className="rounded bg-encre px-3 py-1 font-semibold text-white disabled:opacity-50"
            disabled={freezing}
            onClick={() => {
              onFreeze();
              setConfirming(false);
            }}
          >
            Oui, figer
          </button>
          <button type="button" className="underline" onClick={() => setConfirming(false)}>
            Annuler
          </button>
        </div>
      ) : (
        <button type="button" className="rounded border border-encre px-3 py-1 font-semibold" onClick={() => setConfirming(true)}>
          Figer le planning initial
        </button>
      )}
      {errors.length > 0 && (
        <p role="alert" className="text-red-800">
          {errors.join(" ")}
        </p>
      )}
    </div>
  );
}

function Legend({ frozen }: { frozen: boolean }) {
  return (
    <ul aria-label="Légende du Gantt" className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-slate-700">
      {frozen && (
        <li className="flex items-center gap-2">
          <span aria-hidden className="inline-block h-[3px] w-7 rounded-full bg-encre/60" />
          Planning initial
        </li>
      )}
      <li className="flex items-center gap-2">
        <span aria-hidden className="inline-block h-2.5 w-7 rounded-sm border border-vernis/50 bg-vernis-soft" />
        Prévu
      </li>
      <li className="flex items-center gap-2">
        <span aria-hidden className="inline-block h-2.5 w-7 rounded-sm bg-vernis" />
        Réel
      </li>
      <li className="flex items-center gap-2">
        <span aria-hidden className={`inline-block h-2.5 w-7 rounded-sm ${ACTUAL_STYLES.abandoned}`} />
        Piste abandonnée
      </li>
      <li className="flex items-center gap-2">
        <span aria-hidden className="inline-block size-2.5 rounded-full border-2 border-vernis bg-white" />
        Trace
      </li>
    </ul>
  );
}

function Scale({ range, today }: { range: Range; today: number }) {
  return (
    <div aria-hidden className="relative h-12 border-b border-trait bg-papier text-xs text-slate-600">
      {months(range).map((m) => {
        const s = span(range, m.from, m.to);
        return (
          <span key={m.from} className="absolute top-0 truncate border-l border-trait px-1.5 pt-1 font-medium text-encre first-letter:uppercase" style={{ left: `${s.left}%`, width: `${s.width}%` }}>
            {m.label}
          </span>
        );
      })}
      {mondays(range).map((d) => (
        <span key={d} className="absolute bottom-1 -translate-x-1/2 tabular-nums" style={{ left: `${at(range, d)}%` }}>
          {toIso(d).slice(8).replace(/^0/, "")}
        </span>
      ))}
      {today >= range.start && today <= range.end && (
        <span className="absolute bottom-0 h-2 w-0.5 -translate-x-1/2 bg-niveau-nacq" style={{ left: `${at(range, today)}%` }} />
      )}
    </div>
  );
}

function GanttRow({
  task: t,
  range,
  today,
  editable,
  plan,
  planFrozen,
  dragging,
  onOpen,
  grab,
  follow,
  release,
}: {
  task: Task;
  range: Range;
  today: number;
  editable: boolean;
  plan: { start: number; end: number } | null;
  planFrozen: boolean;
  dragging: boolean;
  onOpen: () => void;
  grab: (mode: DragMode, plan: { start: number; end: number }) => (e: ReactPointerEvent<HTMLElement>) => void;
  follow: (e: ReactPointerEvent<HTMLElement>) => void;
  release: (e: ReactPointerEvent<HTMLElement>) => void;
}) {
  const status = statusOf(t);
  const real = actual(t, today);
  const late = slip(t, today);
  const baseline = baselineOf(t);
  const summary = describe(t, plan, real, late, planFrozen);
  const handle = "absolute inset-y-0 w-2 cursor-ew-resize";

  return (
    <li className="contents">
      <div className="sticky left-0 z-10 flex min-h-14 flex-col justify-center border-b border-r border-trait bg-white px-3 py-1.5">
        <button
          type="button"
          onClick={onOpen}
          className={`text-left font-medium leading-snug hover:text-vernis ${status === "abandoned" ? "text-slate-600 line-through decoration-slate-400" : ""}`}
        >
          {t.title}
        </button>
        <span className="flex items-center gap-2 text-xs text-slate-600">
          {STATUS_LABELS[status]}
          {t.team && <Assignees people={t.assignee_details} />}
        </span>
        <span className="sr-only">{summary}</span>
      </div>
      <div data-lane className="relative min-h-14 border-b border-trait" style={weekLines(range)}>
        {today >= range.start && today <= range.end && (
          <span aria-hidden className="absolute inset-y-0 w-px bg-niveau-nacq/60" style={{ left: `${at(range, today)}%` }} />
        )}
        {baseline && (
          <span
            aria-hidden
            title={`Planning initial : ${dayLabel(baseline.start)} → ${dayLabel(baseline.end)}`}
            className="absolute top-1 h-[3px] rounded-full bg-encre/60"
            style={position(range, baseline.start, baseline.end)}
          />
        )}
        {plan && (
          <div
            aria-hidden
            title={`Prévu : ${dayLabel(plan.start)} → ${dayLabel(plan.end)}`}
            onClick={onOpen}
            onPointerDown={grab("move", plan)}
            onPointerMove={follow}
            onPointerUp={release}
            onPointerCancel={release}
            className={`absolute top-2.5 h-3 rounded-sm border border-vernis/50 bg-vernis-soft ${editable ? "cursor-grab touch-none" : "cursor-pointer"} ${dragging ? "ring-2 ring-vernis/40" : ""}`}
            style={position(range, plan.start, plan.end)}
          >
            {editable && (
              <>
                <span className={`${handle} -left-1`} onPointerDown={grab("start", plan)} onPointerMove={follow} onPointerUp={release} />
                <span className={`${handle} -right-1`} onPointerDown={grab("end", plan)} onPointerMove={follow} onPointerUp={release} />
              </>
            )}
            {dragging && (
              <span className="absolute -top-5 left-0 whitespace-nowrap rounded bg-encre px-1.5 text-xs text-white">
                {dayLabel(plan.start)} → {dayLabel(plan.end)}
              </span>
            )}
          </div>
        )}
        {real && status !== "todo" && (
          <div
            aria-hidden
            onClick={onOpen}
            title={`Réel : ${dayLabel(real.from)} → ${real.open ? "en cours" : dayLabel(real.to)}`}
            className={`absolute top-7 h-3 cursor-pointer ${real.open ? "rounded-l-sm [mask-image:linear-gradient(to_right,black_70%,transparent)]" : "rounded-sm"} ${ACTUAL_STYLES[status]}`}
            style={position(range, real.from, real.to)}
          />
        )}
        {late > 0 && (real ?? plan) && (
          <span
            aria-hidden
            className={`absolute pl-1.5 text-xs font-semibold text-niveau-encours ${real ? "top-6" : "top-2"}`}
            style={{ left: `${after(range, real ? real.to : (plan as { end: number }).end)}%` }}
          >
            +{late} j
          </span>
        )}
        {t.trace_details.map((tr) => (
          <Link
            key={tr.uuid}
            to={`/traces/${tr.uuid}`}
            aria-label={`Trace : ${tr.title}, déposée le ${dayLabel(localDay(new Date(tr.captured_at)))}`}
            title={tr.title}
            className="absolute top-[1.55rem] z-10 size-3 -translate-x-1/2 rounded-full border-2 border-vernis bg-white hover:scale-125 focus-visible:scale-125"
            style={{ left: `${at(range, localDay(new Date(tr.captured_at)))}%` }}
          />
        ))}
      </div>
    </li>
  );
}

/** Juste après un jour, en pourcentage. */
function after(range: Range, day: number): number {
  const s = span(range, day, day);
  return s.left + s.width;
}

function position(range: Range, from: number, to: number) {
  const s = span(range, from, to);
  return { left: `${s.left}%`, width: `${s.width}%` };
}

/** Quadrillage d'une semaine, calé sur les lundis (l'échelle commence un lundi). */
function weekLines(range: Range) {
  const week = (7 / (range.end - range.start + 1)) * 100;
  return {
    backgroundImage: `repeating-linear-gradient(to right, var(--color-trait) 0 1px, transparent 1px ${week}%)`,
  };
}

/** Ce que la ligne montre, pour un lecteur d'écran. */
function describe(t: Task, plan: { start: number; end: number } | null, real: ReturnType<typeof actual>, late: number, planFrozen: boolean): string {
  const parts: string[] = [];
  const baseline = baselineOf(t);
  if (baseline) parts.push(`planning initial du ${dayLabel(baseline.start)} au ${dayLabel(baseline.end)}`);
  else if (planFrozen) parts.push(t.baseline_frozen_at ? "pas de dates au planning initial" : "ajoutée après le planning initial");
  parts.push(plan ? `prévu du ${dayLabel(plan.start)} au ${dayLabel(plan.end)}` : "pas de prévu");
  if (real) {
    const end = statusOf(t) === "abandoned" ? "abandonnée le" : "fini le";
    parts.push(real.open ? `commencé le ${dayLabel(real.from)}, en cours` : `${t.started_on ? `commencé le ${dayLabel(real.from)}, ` : ""}${end} ${dayLabel(real.to)}`);
  }
  if (late > 0) parts.push(`${days(late)} de retard`);
  if (t.trace_details.length) parts.push(`${t.trace_details.length} trace${t.trace_details.length > 1 ? "s" : ""}`);
  return parts.join(" ; ");
}
