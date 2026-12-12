import { describe, expect, it } from "vitest";

import type { Task } from "./api/generated/model";
import { actual, at, baselineOf, days, dragPlan, frozenAt, localDay, mondays, months, planOf, rows, slip, span, timeline, toDay, toIso } from "./gantt";

function task(extra: Partial<Task>): Task {
  return {
    uuid: "t",
    situation: "s",
    owner: "o",
    title: "Tâche",
    status: "todo",
    baseline_start: null,
    baseline_end: null,
    baseline_frozen_at: null,
    trace_details: [],
    team: null,
    assignee_details: [],
    can_edit: true,
    created_at: "2026-10-01T10:00:00Z",
    updated_at: "2026-10-01T10:00:00Z",
    ...extra,
  };
}

const D = toDay;

describe("gantt", () => {
  it("test_jours_iso_et_locaux", () => {
    expect(toIso(D("2026-10-13"))).toBe("2026-10-13");
    expect(D("2026-10-13T23:30:00Z")).toBe(D("2026-10-13"));
    expect(localDay(new Date(2026, 9, 13, 23, 30))).toBe(D("2026-10-13"));
    expect(days(1)).toBe("1 jour");
    expect(days(3)).toBe("3 jours");
  });

  it("test_echelle_du_lundi_au_dimanche", () => {
    const today = D("2026-12-12");
    // Période de la SAÉ (jeudi 1er octobre → vendredi 15 janvier), élargie à une tâche de septembre.
    const range = timeline([task({ planned_start: "2026-09-23", planned_end: "2026-09-30" })], { start: "2026-10-01", end: "2027-01-15" }, today);
    expect([toIso(range.start), toIso(range.end)]).toEqual(["2026-09-21", "2027-01-17"]);
    expect(mondays(range).slice(0, 3).map(toIso)).toEqual(["2026-09-21", "2026-09-28", "2026-10-05"]);
    expect(months(range).map((m) => m.label)).toEqual(["septembre 2026", "octobre 2026", "novembre 2026", "décembre 2026", "janvier 2027"]);
    expect(toIso(months(range)[1]!.from)).toBe("2026-10-01");
    // Sans aucune date : quatre semaines autour d'aujourd'hui.
    const empty = timeline([], {}, today);
    expect([toIso(empty.start), toIso(empty.end)]).toEqual(["2026-11-30", "2027-01-03"]);
  });

  it("test_positions_en_pourcentage", () => {
    const range = { start: 0, end: 9 };
    expect(span(range, 2, 3)).toEqual({ left: 20, width: 20 });
    expect(at(range, 0)).toBe(5);
  });

  it("test_reel_retard_et_ordre", () => {
    const today = D("2026-12-12");
    const done = task({ status: "done", planned_end: "2026-10-20", started_on: "2026-10-12", done_on: "2026-10-23" });
    expect(actual(done, today)).toEqual({ from: D("2026-10-12"), to: D("2026-10-23"), open: false });
    expect(slip(done, today)).toBe(3);
    const doing = task({ status: "doing", planned_end: "2026-12-11", started_on: "2026-12-01" });
    expect(actual(doing, today)).toEqual({ from: D("2026-12-01"), to: today, open: true });
    expect(slip(doing, today)).toBe(1);
    expect(actual(task({ status: "doing" }), today)).toBeNull();
    const dropped = task({ status: "abandoned", planned_end: "2026-10-01", done_on: "2026-10-09" });
    expect(actual(dropped, today)).toEqual({ from: D("2026-10-09"), to: D("2026-10-09"), open: false });
    expect(slip(dropped, today)).toBe(0);
    expect(actual(task({ status: "done" }), today)).toBeNull();
    expect(actual(task({}), today)).toBeNull();
    expect(slip(task({}), today)).toBe(0);
    expect(slip(task({ planned_end: "2027-01-15" }), today)).toBe(0);

    const a = task({ uuid: "a", planned_start: "2026-10-13" });
    const b = task({ uuid: "b", started_on: "2026-10-01", status: "doing" });
    const c = task({ uuid: "c" });
    const d = task({ uuid: "d", planned_start: "2026-10-13", created_at: "2026-09-01T00:00:00Z" });
    expect(rows([a, b, c, d])).toEqual({ dated: [b, d, a], undated: [c] });
  });

  it("test_glisser_le_prevu", () => {
    const plan = { start: 10, end: 14 };
    expect(dragPlan(plan, 2, "move")).toEqual({ start: 12, end: 16 });
    expect(dragPlan(plan, 2, "start")).toEqual({ start: 12, end: 14 });
    expect(dragPlan(plan, 9, "start")).toEqual({ start: 14, end: 14 });
    expect(dragPlan(plan, -9, "end")).toEqual({ start: 10, end: 10 });
    expect(planOf(task({ planned_end: "2026-10-20" }))).toEqual({ start: D("2026-10-20"), end: D("2026-10-20") });
    expect(planOf(task({ planned_start: "2026-10-13" }))).toEqual({ start: D("2026-10-13"), end: D("2026-10-13") });
    expect(planOf(task({}))).toBeNull();
  });

  it("test_planning_initial", () => {
    const today = D("2026-12-12");
    // Replanifiée de la semaine du 13 octobre à celle du 20, finie le 23 : une semaine de retard sur le planning initial.
    const late = task({ status: "done", baseline_start: "2026-10-13", baseline_end: "2026-10-16", planned_end: "2026-10-20", done_on: "2026-10-23", baseline_frozen_at: "2026-09-22T16:00:00Z" });
    expect(slip(late, today)).toBe(7);
    expect(baselineOf(late)).toEqual({ start: D("2026-10-13"), end: D("2026-10-16") });
    expect(baselineOf(task({}))).toBeNull();
    expect(frozenAt([task({}), late, task({ baseline_frozen_at: "2026-09-23T08:00:00Z" })])).toBe("2026-09-22T16:00:00Z");
    expect(frozenAt([task({})])).toBeNull();
    // Le planning initial élargit l'échelle.
    expect(toIso(timeline([task({ baseline_start: "2026-08-31" })], {}, today).start)).toBe("2026-08-31");
  });
});
