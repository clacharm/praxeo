import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Film, FilmFrame, Me } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const student: Me = {
  uuid: "s1",
  username: "p99000001",
  first_name: "Nathan",
  last_name: "Lambert",
  email: "",
  is_student: true,
  dev_login: false,
  tracks: [],
  roles: [],
  departments: [],
};
const teacher: Me = { ...student, uuid: "t1", is_student: false, roles: [{ role: "pae_referent", department: "GEII", scope_type: "", scope_id: "" }] };

const rating = { block: "" as const, scale: null, level: "" as const, observed: null, value: null };
const frame = (overrides: Partial<FilmFrame>): FilmFrame => ({
  assessment: "a1",
  date: "2026-10-23T10:00:00+02:00",
  situation: { uuid: "x1", title: "SAÉ 3.01", kind: "sae" },
  assessors: [{ uuid: "l1", first_name: "Claire", last_name: "Dumas" }],
  grid_version: { uuid: "gv1", grid: "g1", title: "Grille multi-SAÉ", number: 1 },
  grid_changed: false,
  changes: [],
  criteria: [],
  state: [],
  comment: "",
  ...overrides,
});

const film: Film = {
  outcomes: [
    { uuid: "o1", code: "AC21.01", text: "Proposer des solutions", competence: "Concevoir", competence_number: 1, competence_level: 2 },
    { uuid: "o2", code: "AC22.01", text: "Identifier les tests", competence: "Vérifier", competence_number: 2, competence_level: 2 },
  ],
  frames: [
    frame({
      changes: [
        { outcome: "AC21.01", previous: "", level: "in_progress", counted: true, regression: false, regression_decision: "", comment: "Bon début.", observations: [] },
      ],
      criteria: [{ ...rating, key: "result", label: "Résultat", mode: "levels", level: "in_progress" }],
      state: [{ outcome: "AC21.01", level: "in_progress" }],
    }),
    frame({
      assessment: "a2",
      date: "2026-12-04T10:00:00+01:00",
      grid_version: { uuid: "gv2", grid: "g2", title: "Grille SAÉ 3.01", number: 2 },
      grid_changed: true,
      changes: [
        {
          outcome: "AC21.01",
          previous: "in_progress",
          level: "acquired",
          counted: true,
          regression: false,
          regression_decision: "",
          comment: "",
          observations: [{ ...rating, key: "capteur", label: "Capteur étalonné", mode: "binary", observed: true }],
        },
        { outcome: "AC22.01", previous: "", level: "nacq", counted: true, regression: false, regression_decision: "", comment: "", observations: [] },
      ],
      criteria: [
        { ...rating, key: "result", label: "Résultat livré", mode: "levels", level: "acquired" },
        { ...rating, key: "mesure", label: "Mesure", mode: "scale", block: "specific", value: 7, scale: { min: 0, max: 10, min_label: "fausse", max_label: "juste" } },
      ],
      state: [
        { outcome: "AC21.01", level: "acquired" },
        { outcome: "AC22.01", level: "nacq" },
      ],
    }),
  ],
};

function mockApi(me: Me, data: Film, seen: { params?: unknown } = {}) {
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    if (config.url === "/api/v1/me") return { data: me };
    if (config.url === "/api/v1/assessments/film/") {
      seen.params = config.params;
      return { data };
    }
    if (config.url === "/api/v1/enrollments/") {
      return { data: { count: 1, next: null, previous: null, results: [{ student: { uuid: "s1", first_name: "Nathan", last_name: "Lambert" } }] } };
    }
    throw httpError(404, { detail: "Introuvable." });
  });
}

describe("film de la progression", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_rejouer_image_par_image", async () => {
    const user = userEvent.setup();
    mockApi(student, film);
    renderAt("/progression");
    const nav = await screen.findByRole("navigation", { name: "Navigation principale" });
    expect(await within(nav).findByRole("link", { name: "Ma progression" })).toHaveAttribute("href", "/progression");

    // Première image : une première évaluation, avec sa grille et ses critères.
    const image = await screen.findByRole("region", { name: /SAÉ 3.01, le 23\/10\/2026/ });
    expect(within(image).getByText("Grille « Grille multi-SAÉ », version 1")).toBeInTheDocument();
    expect(within(image).getByText("première évaluation")).toBeInTheDocument();
    expect(within(image).getByText("Bon début.")).toBeInTheDocument();
    const state = screen.getByRole("region", { name: "Où en sont les AC le 23/10/2026" });
    expect(within(state).getByText("pas encore évalué")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "← Précédente" })).toBeDisabled();

    // Image suivante : nouvelle grille, progrès, observable, critère propre à la SAÉ.
    await user.click(screen.getByRole("button", { name: "Suivante →" }));
    const next = screen.getByRole("region", { name: /^SAÉ 3.01, le 04\/12\/2026/ });
    expect(within(next).getByText("grille différente de l'évaluation précédente")).toBeInTheDocument();
    expect(within(next).getByText("progrès")).toBeInTheDocument();
    expect(within(within(next).getByRole("list", { name: "Observables de AC21.01" })).getByText("Capteur étalonné : Observé")).toBeInTheDocument();
    expect(within(next).getByText("7 / 10")).toBeInTheDocument();
    expect(screen.getByText("2 / 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rejouer depuis le début" })).toBeInTheDocument();

    // Le suivi des critères par clé garde le dernier libellé ; « – » quand un critère manque.
    const table = screen.getByRole("table");
    expect(within(table).getByRole("rowheader", { name: "Résultat livré" })).toBeInTheDocument();
    expect(within(within(table).getByRole("row", { name: /Mesure/ })).getByText("–")).toBeInTheDocument();

    // Le curseur et les dates mènent à une image.
    await user.click(within(screen.getByRole("list", { name: "Évaluations du film" })).getByRole("button", { name: "23/10/2026" }));
    expect(screen.getByText("1 / 2")).toBeInTheDocument();
  });

  it("test_lecture_continue", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    mockApi(student, film);
    renderAt("/progression");
    await user.click(await screen.findByRole("button", { name: "Lire" }));
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
    await vi.advanceTimersByTimeAsync(2600);
    expect(await screen.findByText("2 / 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rejouer depuis le début" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Rejouer depuis le début" }));
    expect(screen.getByText("1 / 2")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Pause" }));
    expect(screen.getByRole("button", { name: "Lire" })).toBeInTheDocument();
    vi.useRealTimers();
  });

  it("test_film_d_un_etudiant_depuis_sa_fiche", async () => {
    const seen: { params?: unknown } = {};
    mockApi(teacher, { outcomes: [], frames: [] }, seen);
    renderAt("/etudiants/s1/progression");
    expect(await screen.findByRole("heading", { name: "Progression de Nathan Lambert" })).toBeInTheDocument();
    expect(await screen.findByText(/le film commencera avec la première/)).toBeInTheDocument();
    expect(seen.params).toEqual({ student: "s1" });
    expect(screen.getByRole("link", { name: "← Fiche de Nathan Lambert" })).toHaveAttribute("href", "/etudiants/s1");
  });
});
