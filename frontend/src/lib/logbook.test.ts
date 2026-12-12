import { describe, expect, it } from "vitest";

import type { Task } from "./api/generated/model";
import { column, moves, nextOrder, place, rankOf, STATUS_LABELS } from "./logbook";

function task(uuid: string, status: Task["status"], order: number, created = "2026-10-01T10:00:00Z"): Task {
  return {
    uuid,
    situation: "x1",
    owner: "me",
    title: uuid,
    status,
    order,
    done_on: null,
    baseline_start: null, baseline_end: null, baseline_frozen_at: null, trace_details: [],
    team: null,
    assignee_details: [],
    can_edit: true,
    created_at: created,
    updated_at: created,
  };
}

describe("carnet", () => {
  const tasks = [task("b", "todo", 2), task("a", "todo", 1), task("c", "doing", 0), task("d", "todo", 1, "2026-09-01T10:00:00Z"), { ...task("e", "todo", 0), status: undefined, order: undefined }];

  it("test_colonnes_ordonnees", () => {
    expect(column(tasks, "todo").map((t) => t.uuid)).toEqual(["e", "d", "a", "b"]);
    expect(column(tasks, "done")).toEqual([]);
    expect(nextOrder(tasks, "todo")).toBe(3);
    expect(nextOrder(tasks, "done")).toBe(0);
    expect(STATUS_LABELS.abandoned).toBe("Piste abandonnée");
  });

  it("test_deplacements_au_clavier", () => {
    expect(moves("todo").map((m) => m.to)).toEqual(["doing", "abandoned"]);
    expect(moves("doing").map((m) => m.label)).toEqual(["← À faire", "Fait →", "Abandonner"]);
    expect(moves("done").map((m) => m.to)).toEqual(["doing"]);
    expect(moves("abandoned")).toEqual([{ to: "todo", label: "Reprendre" }]);
  });
});

describe("réordonner", () => {
  const board = [task("a", "todo", 0), task("b", "todo", 1), task("c", "todo", 2), task("d", "doing", 5)];
  const order = (tasks: Task[], status: Task["status"] & string) => column(tasks, status).map((t) => `${t.uuid}${t.order}`);

  it("test_poser_une_carte_a_un_rang", () => {
    expect(order(place(board, "c", "todo", 0), "todo")).toEqual(["c0", "a1", "b2"]);
    expect(order(place(board, "a", "todo", 99), "todo")).toEqual(["b0", "c1", "a2"]);
    const moved = place(board, "b", "doing", 0);
    expect(order(moved, "doing")).toEqual(["b0", "d1"]);
    expect(order(moved, "todo")).toEqual(["a0", "c2"]); // la colonne de départ garde ses rangs
    expect(place(board, "zz", "todo", 0)).toEqual(board);
  });

  it("test_rang_dans_la_colonne", () => {
    expect(rankOf(board, board[1] as Task)).toEqual({ rank: 1, size: 3 });
    expect(rankOf(board, board[3] as Task)).toEqual({ rank: 0, size: 1 });
  });
});
