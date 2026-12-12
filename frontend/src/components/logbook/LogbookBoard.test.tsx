import { QueryClientProvider } from "@tanstack/react-query";
import { createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Task, TaskMove, TeamOverview } from "../../lib/api/generated/model";
import { http } from "../../lib/http";
import { column as columnOf, place } from "../../lib/logbook";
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
    started_on: null,
    done_on: null,
    traces: [],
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

function mockApi(initial: Task[], overview?: TeamOverview) {
  let tasks = [...initial];
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    const method = (config.method ?? "GET").toUpperCase();
    if (config.url === "/api/v1/tasks/" && method === "GET") return { data: tasks };
    if (config.url === "/api/v1/tasks/freeze/" && method === "POST") {
      tasks = tasks.map((t) => ({ ...t, baseline_start: t.planned_start ?? null, baseline_end: t.planned_end ?? null, baseline_frozen_at: "2026-12-12T08:00:00Z" }));
      return { data: tasks };
    }
    if (config.url === "/api/v1/tasks/" && method === "POST") {
      const created = task("new", (config.data as Task).title, "todo");
      tasks = [...tasks, created];
      return { data: created };
    }
    const moved = /^\/api\/v1\/tasks\/([^/]+)\/move\/$/.exec(config.url ?? "");
    if (moved && method === "POST") {
      // Comme le serveur : la carte est posée au rang demandé, la colonne d'arrivée est renumérotée.
      const { status, position } = config.data as TaskMove;
      const uuid = moved[1] ?? "";
      tasks = place(tasks, uuid, status, position).map((t) =>
        t.uuid === uuid && status === "done" ? { ...t, done_on: "2026-12-11" } : t,
      );
      return { data: columnOf(tasks, status) };
    }
    const m = /^\/api\/v1\/tasks\/([^/]+)\/$/.exec(config.url ?? "");
    if (m && method === "PATCH") {
      const fields = config.data as Partial<Task>;
      tasks = tasks.map((t) => (t.uuid === m[1] ? { ...t, ...fields, done_on: fields.status === "done" ? "2026-12-11" : "done_on" in fields ? fields.done_on : t.done_on } : t));
      return { data: tasks.find((t) => t.uuid === m[1]) };
    }
    if (m && method === "DELETE") {
      tasks = tasks.filter((t) => t.uuid !== m[1]);
      return { data: null };
    }
    if (config.url === "/api/v1/teams/overview/" && overview) return { data: overview };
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
    expect(await within(column(/^Fait \(1\)/)).findByText("faite le 11/12/2026")).toBeInTheDocument();
    expect(calls.filter((c) => c.url?.endsWith("/move/")).map((c) => c.data)).toEqual([
      { status: "doing", position: 0 },
      { status: "done", position: 0 },
    ]);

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

  it("test_reordonner_les_cartes", async () => {
    const user = userEvent.setup();
    const calls = mockApi([
      task("t1", "Choisir le capteur", "todo", { order: 0 }),
      task("t2", "Câbler la carte", "todo", { order: 1 }),
      task("t3", "Écrire le firmware", "doing", { order: 0, started_on: "2026-12-01" }),
    ]);
    renderBoard();
    const titles = (name: RegExp) =>
      within(column(name))
        .getAllByRole("listitem")
        .map((li) => li.querySelector("button")?.textContent)
        .filter(Boolean);
    await screen.findByText("Câbler la carte");

    // Glisser « Câbler la carte » sur la moitié haute de « Écrire le firmware » : elle se pose au-dessus.
    const data = new Map<string, string>();
    const dataTransfer = { setData: (k: string, v: string) => data.set(k, v), getData: (k: string) => data.get(k) ?? "", effectAllowed: "" };
    fireEvent.dragStart(screen.getByText("Câbler la carte").closest("li") as HTMLElement, { dataTransfer });
    const target = screen.getByText("Écrire le firmware").closest("li") as HTMLElement;
    const over = createEvent.dragOver(target, { dataTransfer });
    Object.defineProperty(over, "clientY", { value: -1 }); // jsdom n'a pas de DragEvent : pas de clientY
    fireEvent(target, over);
    expect(within(column(/^En cours/)).getAllByRole("listitem", { hidden: true })[0]).toHaveAttribute("aria-hidden", "true"); // ligne d'insertion
    fireEvent.drop(target, { dataTransfer });
    await vi.waitFor(() => expect(titles(/^En cours/)).toEqual(["Câbler la carte", "Écrire le firmware"]));
    expect(calls.find((c) => c.url?.endsWith("/move/"))?.data).toEqual({ status: "doing", position: 0 });

    // Au clavier : descendre puis monter ; pas de « Monter » pour la première carte.
    expect(screen.queryByRole("button", { name: "Monter : Câbler la carte" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Descendre : Câbler la carte" }));
    await vi.waitFor(() => expect(titles(/^En cours/)).toEqual(["Écrire le firmware", "Câbler la carte"]));
    expect(screen.queryByRole("button", { name: "Descendre : Câbler la carte" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Monter : Câbler la carte" }));
    await vi.waitFor(() => expect(titles(/^En cours/)).toEqual(["Câbler la carte", "Écrire le firmware"]));
    expect(calls.filter((c) => c.url?.endsWith("/move/")).map((c) => (c.data as TaskMove).position)).toEqual([0, 1, 0]);

    // Reposée à sa place : aucun appel.
    fireEvent.dragStart(screen.getByText("Choisir le capteur").closest("li") as HTMLElement, { dataTransfer });
    fireEvent.drop(column(/^À faire/), { dataTransfer });
    expect(calls.filter((c) => c.url?.endsWith("/move/"))).toHaveLength(3);
  });

  it("test_tableau_d_equipe", async () => {
    const user = userEvent.setup();
    const nathan = { uuid: "me", first_name: "Nathan", last_name: "Lambert" };
    const manon = { uuid: "u-manon", first_name: "Manon", last_name: "Blanc" };
    const team = { uuid: "tm", name: "Station Nord" };
    const calls = mockApi(
      [
        task("t1", "Choisir le capteur", "todo", {
          team,
          assignees: ["me"],
          assignee_details: [nathan],
          traces: ["tr9"],
          trace_details: [{ uuid: "tr9", title: "Plan de Manon", captured_at: "2026-10-02T09:00:00Z", owner: manon }],
        }),
      ],
      {
        can_manage: false,
        can_create: false,
        my_team: "tm",
        teams: [{ ...team, situation: "x1", members: [nathan, manon], can_edit: true, is_mine: true, created_at: "2026-12-12T10:00:00Z" }],
        unassigned: [],
      },
    );
    renderBoard();
    expect(await screen.findByText("Tableau de l'équipe « Station Nord »")).toBeInTheDocument();
    expect(await screen.findByText(/avec Nathan Lambert, Manon Blanc/)).toBeInTheDocument();
    const card = screen.getByText("Choisir le capteur").closest("li") as HTMLElement;
    expect(within(card).getByText("Qui s'en charge : Nathan Lambert")).toBeInTheDocument();
    expect(within(card).getByTitle("Nathan Lambert")).toHaveTextContent("NL");

    // Dans l'éditeur : qui s'en charge, ses propres traces ; celles des coéquipiers restent rattachées.
    await user.click(screen.getByRole("button", { name: "Choisir le capteur" }));
    const dialog = await screen.findByRole("dialog", { name: "Modifier la tâche" });
    const who = within(dialog).getByRole("group", { name: "Qui s'en charge" });
    expect(within(who).getByRole("checkbox", { name: "Nathan Lambert" })).toBeChecked();
    await user.click(within(who).getByRole("checkbox", { name: "Manon Blanc" }));
    expect(await within(dialog).findByText("Traces des coéquipiers : Plan de Manon (Manon Blanc)")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("checkbox", { name: "Comparatif des capteurs" }));
    await user.click(within(dialog).getByRole("button", { name: "Enregistrer" }));
    expect(calls.find((c) => c.method?.toUpperCase() === "PATCH")?.data).toMatchObject({ assignees: ["me", "u-manon"], traces: ["tr9", "tr1"] });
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
    const calls = mockApi([task("t1", "Choisir le capteur", "doing", { can_edit: false, notes: "Voir le DS18B20.", trace_details: [{ uuid: "tr1", title: "Comparatif", captured_at: "2026-10-02T09:00:00Z", owner: { uuid: "me", first_name: "Nathan", last_name: "Lambert" } }] })]);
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

  it("test_gantt_prevu_reel_et_traces", async () => {
    const user = userEvent.setup();
    const calls = mockApi([
      task("t1", "Écrire le plan de tests", "done", {
        planned_start: "2026-10-13",
        planned_end: "2026-10-20",
        started_on: "2026-10-12",
        done_on: "2026-10-23",
        trace_details: [{ uuid: "tr1", title: "Plan de tests", captured_at: "2026-10-20T09:00:00Z", owner: { uuid: "me", first_name: "Nathan", last_name: "Lambert" } }],
      }),
      task("t2", "Liaison LoRa", "abandoned", { planned_start: "2026-10-06", planned_end: "2026-10-13", started_on: "2026-10-07", done_on: "2026-10-09" }),
      task("t3", "Préparer la soutenance", "todo"),
    ]);
    renderBoard(true);
    await user.click(await screen.findByRole("button", { name: "Gantt" }));

    // Les tâches datées par ordre de début, puis celles sans dates à part.
    expect(screen.getAllByRole("button", { name: /Liaison LoRa|Écrire le plan de tests/ }).map((b) => b.textContent)).toEqual([
      "Liaison LoRa",
      "Écrire le plan de tests",
    ]);
    expect(screen.getByText(/prévu du 13 octobre au 20 octobre ; commencé le 12 octobre, fini le 23 octobre ; 3 jours de retard ; 1 trace/)).toBeInTheDocument();
    expect(screen.getByText(/commencé le 7 octobre, abandonnée le 9 octobre/)).toBeInTheDocument();
    expect(screen.getByText("+3 j")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Trace : Plan de tests, déposée le 20 octobre" })).toHaveAttribute("href", "/traces/tr1");
    const undated = screen.getByRole("region", { name: /Sans dates/ });
    expect(undated).toHaveTextContent("Préparer la soutenance");

    // Glisser la barre prévue de deux jours (6 px par jour sans mise en page) la déplace d'autant.
    const bar = screen.getByTitle("Prévu : 13 octobre → 20 octobre");
    fireEvent.pointerDown(bar, { button: 0, clientX: 100, pointerId: 1 });
    fireEvent.pointerMove(bar, { clientX: 112, pointerId: 1 });
    expect(screen.getByText("15 octobre → 22 octobre")).toBeInTheDocument();
    // Le lâcher fait foi, même sans dernier déplacement : trois jours.
    fireEvent.pointerUp(bar, { clientX: 118, pointerId: 1 });
    fireEvent.click(bar);
    await vi.waitFor(() => expect(calls.find((c) => c.method?.toUpperCase() === "PATCH")?.data).toEqual({ planned_start: "2026-10-16", planned_end: "2026-10-23" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    // Une tâche sans dates s'ouvre pour être planifiée.
    await user.click(within(undated).getByRole("button", { name: /Préparer la soutenance/ }));
    expect(await screen.findByRole("dialog", { name: "Modifier la tâche" })).toBeInTheDocument();
  });

  it("test_dates_reelles_corrigees_dans_la_fenetre", async () => {
    const user = userEvent.setup();
    const calls = mockApi([task("t1", "Choisir le microcontrôleur", "done", { started_on: "2026-10-01", done_on: "2026-10-06" })]);
    renderBoard(true);
    await user.click(await screen.findByRole("button", { name: "Choisir le microcontrôleur" }));
    const dialog = await screen.findByRole("dialog", { name: "Modifier la tâche" });
    expect(within(dialog).getByRole("group", { name: "Dates réelles" })).toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText("Commencée le"), { target: { value: "2026-09-30" } });
    fireEvent.change(within(dialog).getByLabelText("Faite le"), { target: { value: "2026-10-07" } });
    await user.click(within(dialog).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() =>
      expect(calls.find((c) => c.method?.toUpperCase() === "PATCH")?.data).toMatchObject({ started_on: "2026-09-30", done_on: "2026-10-07" }),
    );
    expect(await screen.findByText(/faite le 07\/10\/2026/)).toBeInTheDocument();
  });

  it("test_tache_a_faire_sans_dates_reelles", async () => {
    const user = userEvent.setup();
    const calls = mockApi([task("t1", "Câbler la carte", "todo")]);
    renderBoard(true);
    await user.click(await screen.findByRole("button", { name: "Câbler la carte" }));
    const dialog = await screen.findByRole("dialog", { name: "Modifier la tâche" });
    expect(within(dialog).queryByRole("group", { name: "Dates réelles" })).not.toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => expect(calls.find((c) => c.method?.toUpperCase() === "PATCH")?.data).not.toHaveProperty("started_on"));
  });

  it("test_figer_le_planning_initial", async () => {
    const user = userEvent.setup();
    const calls = mockApi([
      task("t1", "Écrire le plan de tests", "todo", { planned_start: "2026-10-13", planned_end: "2026-10-20" }),
    ]);
    renderBoard(true);
    await user.click(await screen.findByRole("button", { name: "Gantt" }));
    await user.click(screen.getByRole("button", { name: "Figer le planning initial" }));
    expect(screen.getByText(/ne pourra plus être modifié/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Oui, figer" }));
    expect(await screen.findByText(/Planning initial figé le 12\/12\/2026/)).toBeInTheDocument();
    expect(calls.find((c) => c.url === "/api/v1/tasks/freeze/")?.data).toEqual({ situation: "x1" });
    expect(screen.queryByRole("button", { name: "Figer le planning initial" })).not.toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Légende du Gantt" })).toHaveTextContent("Planning initial");
    expect(screen.getByText(/planning initial du 13 octobre au 20 octobre ; prévu du 13 octobre au 20 octobre/)).toBeInTheDocument();
    expect(screen.getByTitle("Planning initial : 13 octobre → 20 octobre")).toBeInTheDocument();
  });

  it("test_planning_initial_vu_de_l_equipe", async () => {
    mockApi([
      task("t1", "Écrire le plan de tests", "done", {
        can_edit: false,
        baseline_start: "2026-10-13",
        baseline_end: "2026-10-16",
        baseline_frozen_at: "2026-09-22T16:00:00Z",
        planned_start: "2026-10-13",
        planned_end: "2026-10-20",
        started_on: "2026-10-12",
        done_on: "2026-10-23",
      }),
      task("t2", "Mesurer l'autonomie", "todo", { can_edit: false, planned_start: "2026-12-14", planned_end: "2026-12-18" }),
    ]);
    const user = userEvent.setup();
    renderBoard(false, "s1");
    await user.click(await screen.findByRole("button", { name: "Gantt" }));
    expect(screen.getByText(/Planning initial figé le 22\/09\/2026/)).toBeInTheDocument();
    expect(screen.getByText("+7 j")).toBeInTheDocument(); // mesuré sur le planning initial, pas sur le prévu
    expect(screen.getByText(/ajoutée après le planning initial/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Figer le planning initial" })).not.toBeInTheDocument();
  });
});
