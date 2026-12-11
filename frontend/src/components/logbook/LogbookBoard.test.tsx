import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Task } from "../../lib/api/generated/model";
import { http } from "../../lib/http";
import { createQueryClient } from "../../lib/queryClient";
import { httpError, type RequestConfig } from "../../test/http";
import { LogbookBoard } from "./LogbookBoard";

function task(uuid: string, title: string, status: Task["status"], extra: Partial<Task> = {}): Task {
  return {
    uuid,
    situation: "x1",
    owner: "me",
    title,
    notes: "",
    status,
    order: 0,
    planned_start: null,
    planned_end: null,
    done_on: null,
    traces: [],
    trace_details: [],
    can_edit: true,
    created_at: "2026-10-01T10:00:00Z",
    updated_at: "2026-10-01T10:00:00Z",
    ...extra,
  };
}

function mockApi(initial: Task[]) {
  let tasks = [...initial];
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    const method = (config.method ?? "GET").toUpperCase();
    if (config.url === "/api/v1/tasks/" && method === "GET") return { data: tasks };
    if (config.url === "/api/v1/tasks/" && method === "POST") {
      const created = task("new", (config.data as Task).title, "todo");
      tasks = [...tasks, created];
      return { data: created };
    }
    const m = /^\/api\/v1\/tasks\/([^/]+)\/$/.exec(config.url ?? "");
    if (m && method === "PATCH") {
      const fields = config.data as Partial<Task>;
      tasks = tasks.map((t) => (t.uuid === m[1] ? { ...t, ...fields, done_on: fields.status === "done" ? "2026-12-11" : t.done_on } : t));
      return { data: tasks.find((t) => t.uuid === m[1]) };
    }
    if (m && method === "DELETE") {
      tasks = tasks.filter((t) => t.uuid !== m[1]);
      return { data: null };
    }
    if (config.url === "/api/v1/traces/") {
      return { data: { count: 1, next: null, previous: null, results: [{ uuid: "tr1", title: "Comparatif des capteurs" }] } };
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

function renderBoard(editable = true, student?: string) {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter>
        <LogbookBoard situation="x1" student={student} editable={editable} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const column = (name: RegExp) => screen.getByRole("region", { name });

describe("carnet de suivi", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_kanban_quatre_colonnes_et_deplacement_au_clavier", async () => {
    const user = userEvent.setup();
    const calls = mockApi([task("t1", "Choisir le capteur", "todo"), task("t2", "Piste Bluetooth", "abandoned")]);
    renderBoard();
    expect(await screen.findByRole("region", { name: "À faire (1)" })).toHaveTextContent("Choisir le capteur");
    for (const name of [/^En cours \(0\)/, /^Fait \(0\)/, /^Piste abandonnée \(1\)/]) expect(column(name)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "En cours → : Choisir le capteur" }));
    expect(await within(column(/^En cours \(1\)/)).findByText("Choisir le capteur")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Fait → : Choisir le capteur" }));
    expect(await within(column(/^Fait \(1\)/)).findByText("fait le 11/12/2026")).toBeInTheDocument();
    expect(calls.filter((c) => c.method?.toUpperCase() === "PATCH").map((c) => (c.data as Task).status)).toEqual(["doing", "done"]);

    await user.click(screen.getByRole("button", { name: "Reprendre : Piste Bluetooth" }));
    expect(await within(column(/^À faire \(1\)/)).findByText("Piste Bluetooth")).toBeInTheDocument();
  });

  it("test_glisser_deposer", async () => {
    mockApi([task("t1", "Choisir le capteur", "todo")]);
    renderBoard();
    const card = (await screen.findByText("Choisir le capteur")).closest("li");
    const data = new Map<string, string>();
    const dataTransfer = { setData: (k: string, v: string) => data.set(k, v), getData: (k: string) => data.get(k) ?? "", effectAllowed: "" };
    fireEvent.dragStart(card as HTMLElement, { dataTransfer });
    fireEvent.dragOver(column(/^Piste abandonnée/), { dataTransfer });
    fireEvent.drop(column(/^Piste abandonnée/), { dataTransfer });
    expect(await within(column(/^Piste abandonnée \(1\)/)).findByText("Choisir le capteur")).toBeInTheDocument();
  });

  it("test_ajouter_modifier_supprimer", async () => {
    const user = userEvent.setup();
    const calls = mockApi([]);
    renderBoard();
    await user.type(await screen.findByLabelText("Nouvelle tâche"), "Câbler la carte");
    await user.click(screen.getByRole("button", { name: "Ajouter" }));
    expect(await within(column(/^À faire \(1\)/)).findByText("Câbler la carte")).toBeInTheDocument();
    expect(calls.find((c) => c.method?.toUpperCase() === "POST")?.data).toMatchObject({ situation: "x1", title: "Câbler la carte", status: "todo" });

    await user.click(screen.getByRole("button", { name: "Câbler la carte" }));
    const dialog = await screen.findByRole("dialog", { name: "Modifier la tâche" });
    await user.type(within(dialog).getByLabelText("Fin prévue"), "2026-12-20");
    await user.click(await within(dialog).findByRole("checkbox", { name: "Comparatif des capteurs" }));
    await user.click(within(dialog).getByRole("button", { name: "Enregistrer" }));
    const patchCall = calls.find((c) => c.method?.toUpperCase() === "PATCH");
    expect(patchCall?.data).toMatchObject({ planned_end: "2026-12-20", planned_start: null, traces: ["tr1"] });
    expect(await screen.findByText("prévu au 20/12/2026")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Câbler la carte" }));
    await user.click(await screen.findByRole("button", { name: "Supprimer la tâche" }));
    await user.click(screen.getByRole("button", { name: "Oui, supprimer" }));
    expect(await screen.findByRole("region", { name: "À faire (0)" })).toBeInTheDocument();
  });

  it("test_vue_liste_et_lecture_seule_pour_l_equipe", async () => {
    const user = userEvent.setup();
    const calls = mockApi([task("t1", "Choisir le capteur", "doing", { can_edit: false, notes: "Voir le DS18B20.", trace_details: [{ uuid: "tr1", title: "Comparatif" }] })]);
    renderBoard(false, "s1");
    expect(await screen.findByText("Choisir le capteur")).toBeInTheDocument();
    expect(calls[0]?.params).toEqual({ situation: "x1", student: "s1" });
    expect(screen.queryByLabelText("Nouvelle tâche")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Fait →/ })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Liste" }));
    expect(screen.getByRole("button", { name: "Liste" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("region", { name: "En cours (1)" })).toHaveTextContent("1 trace");
    await user.click(screen.getByRole("button", { name: "Choisir le capteur" }));
    const dialog = await screen.findByRole("dialog", { name: "Tâche" });
    expect(dialog).toHaveTextContent("Voir le DS18B20.");
    expect(within(dialog).queryByRole("button", { name: "Enregistrer" })).not.toBeInTheDocument();
  });
});
