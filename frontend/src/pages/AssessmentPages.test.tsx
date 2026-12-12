import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Assessment, GridVersion, Me, PortfolioDetail, RosterEntry, Situation } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const lead: Me = {
  uuid: "lead",
  username: "c.responsable",
  first_name: "Camille",
  last_name: "Responsable",
  email: "",
  is_student: false,
  dev_login: false,
  tracks: [],
  roles: [{ role: "situation_lead", department: "GEII", scope_type: "situation", scope_id: "x1" }],
  departments: [],
};
const student: Me = { ...lead, uuid: "s1", is_student: true, roles: [], first_name: "Franck", last_name: "Barthelemy" };

const sae: Situation = {
  uuid: "x1",
  kind: "sae",
  origin: "institutional",
  department: "GEII",
  semester: "sem1",
  semester_label: "S1 · 2026-2027",
  owner: null,
  title: "SAÉ 1.02",
  description: "",
  starts_on: null,
  ends_on: null,
  targeted_outcomes: ["o1", "o2"],
  outcomes: [
    { uuid: "o1", code: "AC12.01", text: "Appliquer une procédure d'essais" },
    { uuid: "o2", code: "AC12.02", text: "Compléter un PV d'essais" },
  ],
  audience: null,
  can_edit: true,
};

const gridVersion: GridVersion = {
  uuid: "gv1",
  grid: "g1",
  grid_title: "Grille SAÉ 1.02",
  number: 2,
  note: "",
  content: {
    criteria: [
      { key: "approach", label: "Démarche", question: "Comment ?", mode: "levels", block: "transversal", descriptors: { acquired: "Méthodique et traçable." } },
      { key: "demo", label: "Démonstration", mode: "binary", block: "specific" },
      { key: "oral", label: "Oral", mode: "scale", block: "specific", scale: { min: 0, max: 20, min_label: "Hésitant", max_label: "Assuré" } },
    ],
    dimensions: [],
    observables: [{ outcome: "AC12.01", criteria: [{ key: "calibre", label: "Calibre adapté", mode: "binary" }] }],
  },
  created_by: null,
  created_at: "2026-12-01T09:00:00Z",
  published_at: "2026-12-01T09:00:00Z",
  published_by: null,
  previous: null,
  can_edit: false,
};

const person = { uuid: "s1", first_name: "Franck", last_name: "Barthelemy" };
const colleague = { uuid: "c2", first_name: "Dominique", last_name: "Collègue" };
const roster: RosterEntry[] = [
  { student: person, assessment: null, groups: ["TD1"], trace_count: 0, contextualized_count: 0, proof_count: 0, positioned_count: 0, last_deposit: null },
];

function assessment(overrides: Partial<Assessment> = {}): Assessment {
  return {
    uuid: "a1",
    student: person,
    situation: { uuid: "x1", title: "SAÉ 1.02", kind: "sae" },
    grid_version: { uuid: "gv1", grid: "g1", title: "Grille SAÉ 1.02", number: 2 },
    assessors: [{ uuid: "lead", first_name: "Camille", last_name: "Responsable" }],
    comment: "",
    outcomes: [
      {
        outcome: { uuid: "o1", code: "AC12.01", text: "Appliquer une procédure d'essais", level: 1 },
        level: "acquired",
        comment: "rigoureux",
        proofs: [],
        observations: [{ key: "calibre", level: "", observed: true, value: null }],
        regression: false,
        regression_decision: "",
        regression_note: "",
      },
    ],
    criteria: [
      { criterion: "approach", level: "acquired", observed: null, value: null, comment: "" },
      { criterion: "oral", level: "", observed: null, value: 14, comment: "" },
    ],
    axes: [{ id: 1, text: "Noter le calibre", outcomes: ["AC12.01"] }],
    published_at: null,
    created_at: "2026-12-10T09:00:00Z",
    updated_at: "2026-12-10T09:00:00Z",
    can_edit: true,
    can_publish: true,
    ...overrides,
  };
}

const page = (results: unknown[]) => ({ data: { count: results.length, next: null, previous: null, results } });
type Handler = (config: RequestConfig) => unknown;

function mockApi(me: Me, assessments: Assessment[], extra: Record<string, Handler> = {}) {
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    const key = `${config.method?.toUpperCase() ?? "GET"} ${config.url}`;
    if (extra[key]) return { data: await extra[key](config) };
    switch (config.url) {
      case "/api/v1/me":
        return { data: me };
      case "/api/v1/situations/x1/":
        return { data: sae };
      case "/api/v1/assessments/roster/":
        if (me.is_student) throw httpError(403, { detail: "Réservé." });
        return { data: roster };
      case "/api/v1/assessments/":
        return page(assessments);
      case "/api/v1/grid-versions/in-effect/":
      case "/api/v1/grid-versions/gv1/":
        return { data: gridVersion };
      case "/api/v1/assessments/assessors/":
        return { data: [{ uuid: "lead", first_name: "Camille", last_name: "Responsable" }, colleague] };
      case "/api/v1/regressions/":
        return page([]);
      case "/api/v1/proofs/":
      case "/api/v1/traces/":
      case "/api/v1/positionings/":
      case "/api/v1/semesters/":
      case "/api/v1/situations/":
        return page([]);
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

describe("évaluation d'une SAÉ", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_liste_des_etudiants_a_evaluer", async () => {
    mockApi(lead, []);
    renderAt("/situations/x1?onglet=evaluation");
    const section = await screen.findByRole("tabpanel", { name: "Évaluation" });
    expect(within(section).getByRole("link", { name: "Barthelemy Franck" })).toHaveAttribute("href", "/situations/x1/evaluations/s1");
    expect(within(section).getByText("à évaluer")).toBeInTheDocument();
  });

  it("test_brouillon_puis_publication", async () => {
    const user = userEvent.setup();
    let created: unknown;
    let patched: unknown;
    let published: unknown;
    let listed: Assessment[] = [];
    mockApi(lead, [], {
      "GET /api/v1/assessments/": () => page(listed).data,
      "POST /api/v1/assessments/": (config) => {
        created = config.data;
        listed = [assessment()];
        return assessment();
      },
      "PATCH /api/v1/assessments/a1/": (config) => {
        patched = config.data;
        return assessment();
      },
      "POST /api/v1/assessments/a1/publish/": (config) => {
        published = config.data;
        return assessment({ published_at: "2026-12-10T10:00:00Z", can_edit: false, can_publish: false });
      },
    });
    renderAt("/situations/x1/evaluations/s1");
    expect(await screen.findByRole("heading", { level: 1, name: "Évaluation de Franck Barthelemy" })).toBeInTheDocument();
    const ac1 = screen.getByRole("radiogroup", { name: "Niveau AC12.01" });
    await user.click(within(ac1).getByRole("radio", { name: "Acquis" }));
    expect(screen.getByText("Axes attendus : 1 · saisis : 0")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ajouter un axe" }));
    await user.type(screen.getByRole("textbox", { name: "Axe 1" }), "Noter le calibre");
    await user.click(screen.getByRole("checkbox", { name: "AC12.01" }));
    expect(screen.getByText("Axes attendus : 1 · saisis : 1")).toBeInTheDocument();
    const approach = screen.getByRole("radiogroup", { name: "Démarche" });
    await user.click(within(approach).getByRole("radio", { name: "Acquis" }));
    expect(screen.getByText("Méthodique et traçable.")).toBeInTheDocument();
    await user.click(within(screen.getByRole("radiogroup", { name: "Démonstration" })).getByRole("radio", { name: "Non observé" }));
    const oral = screen.getByRole("group", { name: "Oral" });
    await user.click(within(oral).getByRole("button", { name: "Noter sur le curseur" }));
    fireEvent.change(within(oral).getByRole("slider", { name: "Oral, de 0 à 20" }), { target: { value: "14" } });
    expect(within(oral).getByText("14 / 20")).toBeInTheDocument();
    const calibre = screen.getByRole("radiogroup", { name: "AC12.01 : Calibre adapté" });
    await user.click(within(calibre).getByRole("radio", { name: "Observé" }));
    expect(screen.getByText(/Grille « Grille SAÉ 1.02 », version 2/)).toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: "Commentaire AC12.01" }), "rigoureux");
    const coAssessors = screen.getByRole("group", { name: "Co-évaluateurs" });
    expect(within(coAssessors).queryByRole("checkbox", { name: "Camille Responsable" })).not.toBeInTheDocument();
    await user.click(within(coAssessors).getByRole("checkbox", { name: "Dominique Collègue" }));
    await user.click(screen.getByRole("button", { name: "Enregistrer le brouillon" }));
    expect(await screen.findByText("Brouillon enregistré.")).toBeInTheDocument();
    expect(created).toEqual({
      student: "s1",
      situation: "x1",
      grid_version: "gv1",
      assessors: ["lead", "c2"],
      comment: "",
      outcomes: [
        {
          outcome: "o1",
          level: "acquired",
          comment: "rigoureux",
          proofs: [],
          observations: [{ key: "calibre", level: "", observed: true, value: null }],
        },
      ],
      criteria: [
        { criterion: "approach", level: "acquired", observed: null, value: null },
        { criterion: "demo", level: "", observed: false, value: null },
        { criterion: "oral", level: "", observed: null, value: 14 },
      ],
      axes: [{ text: "Noter le calibre", outcomes: ["o1"] }],
    });
    expect(screen.getByRole("textbox", { name: "Commentaire AC12.01" })).toHaveValue("rigoureux");
    await user.click(screen.getByRole("button", { name: "Publier l'évaluation" }));
    const confirm = screen.getByRole("alertdialog", { name: /Publier définitivement/ });
    await user.click(within(confirm).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(published).toBeUndefined();
    await user.click(screen.getByRole("button", { name: "Publier l'évaluation" }));
    expect(screen.getByRole("button", { name: "Confirmer la publication" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Confirmer la publication" }));
    expect(await screen.findByText("Évaluation publiée.")).toBeInTheDocument();
    expect(patched).toMatchObject({ outcomes: [{ outcome: "o1", level: "acquired" }] });
    expect(published).toEqual({ confirm_regression: false });
  });

  it("test_regression_a_confirmer", async () => {
    const user = userEvent.setup();
    const confirmations: unknown[] = [];
    mockApi(lead, [assessment()], {
      "PATCH /api/v1/assessments/a1/": () => assessment(),
      "POST /api/v1/assessments/a1/publish/": (config) => {
        confirmations.push(config.data);
        if (!(config.data as { confirm_regression: boolean }).confirm_regression) {
          throw httpError(400, { code: "regression", outcomes: ["AC12.01"], detail: "Ces AC étaient validés." });
        }
        return assessment({ published_at: "2026-12-10T10:00:00Z", can_edit: false });
      },
    });
    renderAt("/situations/x1/evaluations/s1");
    await user.click(await screen.findByRole("button", { name: "Publier l'évaluation" }));
    await user.click(screen.getByRole("button", { name: "Confirmer la publication" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Ces AC étaient validés. (AC12.01)");
    await user.click(within(alert).getByRole("button", { name: "Confirmer la régression et publier" }));
    expect(await screen.findByText("Évaluation publiée.")).toBeInTheDocument();
    expect(confirmations).toEqual([{ confirm_regression: false }, { confirm_regression: true }]);
  });

  it("test_erreurs_de_publication_affichees", async () => {
    const user = userEvent.setup();
    mockApi(lead, [assessment()], {
      "PATCH /api/v1/assessments/a1/": () => assessment(),
      "POST /api/v1/assessments/a1/publish/": () => {
        throw httpError(400, { detail: ["AC12.01 (acquis) : 1 axe(s) attendu(s), 0 saisi(s)."] });
      },
    });
    renderAt("/situations/x1/evaluations/s1");
    await user.click(await screen.findByRole("button", { name: "Publier l'évaluation" }));
    await user.click(screen.getByRole("button", { name: "Confirmer la publication" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("AC12.01 (acquis) : 1 axe(s) attendu(s), 0 saisi(s).");
  });

  it("test_evaluation_publiee_et_nouvelle", async () => {
    const user = userEvent.setup();
    mockApi(lead, [assessment({ published_at: "2026-12-10T10:00:00Z", can_edit: false, can_publish: false })]);
    renderAt("/situations/x1/evaluations/s1");
    const published = await screen.findByRole("region", { name: "Évaluations publiées" });
    expect(within(published).getByText("rigoureux")).toBeInTheDocument();
    expect(within(published).getByText("Acquis")).toBeInTheDocument();
    expect(within(published).getByText("Grille « Grille SAÉ 1.02 », version 2")).toBeInTheDocument();
    expect(await within(published).findByText("Démarche : Acquis")).toBeInTheDocument();
    expect(within(published).getByText("Oral : 14 (de 0 « Hésitant » à 20 « Assuré »)")).toBeInTheDocument();
    expect(within(published).getByRole("list", { name: "Observables de AC12.01" })).toHaveTextContent("Calibre adapté : Observé");
    expect(within(published).getByText(/Noter le calibre/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Publier l'évaluation" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Nouvelle évaluation" }));
    expect(screen.getByRole("button", { name: "Publier l'évaluation" })).toBeInTheDocument();
  });

  it("test_page_refusee_sans_droit", async () => {
    mockApi(student, []);
    renderAt("/situations/x1/evaluations/s1");
    expect(await screen.findByRole("alert", {}, { timeout: 4000 })).toHaveTextContent("Vous ne pouvez pas évaluer dans cette situation.");
  });
});

describe("côté étudiant", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_positionnement_dans_la_situation", async () => {
    const user = userEvent.setup();
    let body: unknown;
    mockApi(student, [assessment({ published_at: "2026-12-10T10:00:00Z", can_edit: false })], {
      "POST /api/v1/positionings/": (config) => {
        body = config.data;
        return { uuid: "p1", student: "s1", outcome: "o1", situation: "x1", value: "acquired", created_at: "2026-12-10T10:00:00Z" };
      },
    });
    renderAt("/situations/x1?onglet=evaluation");
    const section = await screen.findByRole("region", { name: "Mon positionnement dans cette situation" });
    expect(screen.queryByRole("tab", { name: "Suivi" })).not.toBeInTheDocument();
    await user.selectOptions(within(section).getByRole("combobox", { name: "Mon positionnement AC12.01" }), "acquired");
    await vi.waitFor(() => expect(body).toEqual({ outcome: "o1", value: "acquired", situation: "x1" }));
    expect(await within(section).findByRole("status")).toHaveTextContent("Enregistré");
    expect(within(section).getByText("rigoureux")).toBeInTheDocument();
    // La grille de la SAÉ se consulte depuis la page.
    await user.click(within(section).getByText(/Grille d'évaluation de la SAÉ/));
    expect(within(section).getByRole("table", { name: "Critères propres à la SAÉ" })).toBeInTheDocument();
  });

  it("test_progression_dans_le_pae", async () => {
    const portfolio: PortfolioDetail = {
      uuid: "p1",
      student: person,
      competence: { uuid: "c2", number: 2, short_name: "Vérifier", name: "Vérifier la partie GEII" },
      level: 1,
      proof_count: 1,
      complete_count: 1,
      validated_count: 0,
      outcome_count: 2,
      proven_outcome_count: 1,
      outcomes: [
        {
          uuid: "o1",
          code: "AC12.01",
          text: "Appliquer une procédure d'essais",
          level: 1,
          proof_count: 1,
          validated_proof_count: 0,
          strength: "none",
          traces: [],
          current: { level: "in_progress", date: "2026-12-10T10:00:00Z", situation: "SAÉ 1.02", regression: true, regression_decision: "pending" },
          validations: [{ level: "acquired", date: "2026-11-20T10:00:00Z", situation: "SAÉ 1.01", regression: false, regression_decision: "" }],
          positioning: { value: "acquired", date: "2026-12-01T10:00:00Z", situation: null },
          axes: ["Noter le calibre"],
        },
      ],
      components: [],
      can_edit: true,
    };
    mockApi(student, [], { "GET /api/v1/portfolios/p1/": () => portfolio });
    renderAt("/pae/p1");
    const item = (await screen.findByText("Appliquer une procédure d'essais")).closest("li")!;
    expect(item).toHaveTextContent("En cours d'acquisition");
    expect(item).toHaveTextContent("régression signalée au responsable de compétence");
    expect(item).toHaveTextContent("Validé : SAÉ 1.01 le 20/11/2026 (acquis)");
    expect(item).toHaveTextContent("écart : positionnement au-dessus de l'évaluation");
    expect(item).toHaveTextContent("Axe : Noter le calibre");
    expect(within(item).getByRole("combobox", { name: "Mon positionnement AC12.01" })).toHaveValue("acquired");
  });
});
