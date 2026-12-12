import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Me, Portfolio, PortfolioDetail, Proof, Trace } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const student: Me = {
  uuid: "me",
  username: "p99000101",
  first_name: "Franck",
  last_name: "Barthelemy",
  email: "franck@example.org",
  is_student: true,
  dev_login: false,
  tracks: [],
  roles: [],
  departments: [],
};
const director: Me = {
  ...student,
  uuid: "dir",
  is_student: false,
  roles: [{ role: "director", department: "GEII", scope_type: "", scope_id: null }],
};

const owner = { uuid: "me", first_name: "Franck", last_name: "Barthelemy" };
const design = { uuid: "c1", number: 1, short_name: "Concevoir", name: "Concevoir la partie GEII d'un système" };

const summary: Portfolio = {
  uuid: "p1",
  student: owner,
  competence: design,
  level: 1,
  proof_count: 1,
  complete_count: 0,
  validated_count: 0,
  outcome_count: 2,
  proven_outcome_count: 1,
};

const trace1 = {
  uuid: "t1",
  title: "Schéma bloc de l'alimentation",
  captured_at: "2026-10-09T09:00:00Z",
  situation: "SAÉ 1.01",
  situation_uuid: "x1",
  context_status: "to_contextualize" as const,
  in_proof: true,
};

function detail(overrides: Partial<PortfolioDetail> = {}): PortfolioDetail {
  return {
    ...summary,
    outcomes: [
      { uuid: "o1", code: "AC11.01", text: "Produire une analyse fonctionnelle", level: 1, proof_count: 1, validated_proof_count: 1, strength: "weak", traces: [trace1], current: null, validations: [], positioning: null, axes: [] },
      { uuid: "o2", code: "AC11.02", text: "Réaliser un prototype", level: 1, proof_count: 0, validated_proof_count: 0, strength: "none", traces: [], current: null, validations: [], positioning: null, axes: [] },
    ],
    components: [{ id: 7, code: "CE1.01", text: "en respectant les normes" }],
    can_edit: true,
    ...overrides,
  };
}

const trace: Trace = {
  uuid: "t1",
  kind: "text",
  title: "Prototype de l'alimentation",
  body: "Montage complet.",
  url: "",
  captured_at: "2026-10-09T09:00:00Z",
  situation: { uuid: "x1", title: "SAÉ 1.01", kind: "sae" },
  owner,
  files: [],
  contextualization: { who: "binôme", when: "octobre", what: "prototype", where: "TP" },
  context_status: "done",
  created_at: "2026-10-09T09:00:00Z",
  updated_at: "2026-10-09T09:00:00Z",
  can_edit: true,
  outcomes: [],
  components: [],
  professional_situations: [],
  uses: [],
};

function proof(overrides: Partial<Proof> = {}): Proof {
  return {
    uuid: "pr1",
    portfolio: "p1",
    competence: design,
    student: { uuid: student.uuid, first_name: student.first_name, last_name: student.last_name },
    title: trace.title,
    traces: [trace],
    situations: [trace.situation],
    outcomes: [{ uuid: "o1", code: "AC11.01", text: "Produire une analyse fonctionnelle", level: 1 }],
    components: [],
    analysis: { why: "", how: "", mine: "" },
    status: "incomplete",
    order: 0,
    created_at: "2026-12-10T09:00:00Z",
    updated_at: "2026-12-10T09:00:00Z",
    can_edit: true,
    state: "draft",
    state_changed_at: null,
    events: [],
    can_submit: true,
    can_withdraw: false,
    can_review: false,
    can_revoke: false,
    can_delete: true,
    ...overrides,
  };
}

const page = (results: unknown[]) => ({ data: { count: results.length, next: null, previous: null, results } });

function mockApi(me: Me, extra: Record<string, (config: RequestConfig) => unknown> = {}, current: Partial<Record<string, unknown>> = {}) {
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    const key = `${config.method?.toUpperCase() ?? "GET"} ${config.url}`;
    if (extra[key]) return { data: await extra[key](config) };
    switch (config.url) {
      case "/api/v1/me":
        return { data: me };
      case "/api/v1/portfolios/":
        return page([summary]);
      case "/api/v1/portfolios/p1/":
        return { data: current.portfolio ?? detail() };
      case "/api/v1/proofs/":
        return page([proof()]);
      case "/api/v1/proofs/pr1/":
        return { data: current.proof ?? proof() };
      case "/api/v1/traces/":
        return page([trace, { ...trace, uuid: "t2", title: "Mesure", uses: [{ proof: "x", portfolio: "p2", competence: "Vérifier" }] }]);
      case "/api/v1/traces/t1/":
        return { data: current.trace ?? trace };
      case "/api/v1/situations/":
      case "/api/v1/semesters/":
        return page([]);
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

describe("PAÉ", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_mon_pae_liste_les_competences", async () => {
    mockApi(student);
    renderAt("/pae");
    const card = (await screen.findByRole("link", { name: "Concevoir" })).closest("li")!;
    expect(within(card).getByRole("link", { name: "Concevoir" })).toHaveAttribute("href", "/pae/p1");
    expect(card).toHaveTextContent("Niveau 1 · 1 preuve (0 complète) · AC prouvés : 1 / 2");
    expect(screen.getByRole("link", { name: "Mon PAÉ" })).toHaveAttribute("href", "/pae");
  });

  it("test_export_pdf", async () => {
    const user = userEvent.setup();
    const saved: string[] = [];
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: vi.fn(() => "blob:pae"), revokeObjectURL: vi.fn() }));
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      saved.push(this.download);
    });
    let fail = true;
    const calls = mockApi(student, {
      "GET /api/v1/portfolios/p1/export/": () => {
        if (fail) throw httpError(503, new Blob([JSON.stringify({ detail: "L'export PDF n'est pas activé sur ce serveur." })]));
        return new Blob(["%PDF"]);
      },
    });
    renderAt("/pae/p1");
    await user.click(await screen.findByRole("button", { name: "document PDF" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("L'export PDF n'est pas activé sur ce serveur.");
    expect(calls.at(-1)).toMatchObject({ params: { as: "pdf" }, responseType: "blob" });

    fail = false;
    await user.click(screen.getByRole("button", { name: "document PDF" }));
    await vi.waitFor(() => expect(saved).toEqual(["pae.pdf"]));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("test_page_du_pae_et_ajout_d_une_preuve", async () => {
    const user = userEvent.setup();
    let body: unknown;
    mockApi(student, {
      "POST /api/v1/proofs/": (config) => {
        body = config.data;
        return proof({ uuid: "pr1" });
      },
    });
    renderAt("/pae/p1");
    expect(await screen.findByRole("heading", { level: 1, name: "PAÉ Concevoir" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Apprentissages critiques (1 / 2 prouvés)" })).toBeInTheDocument();
    // PAÉ vivant : sous l'AC, la trace reliée ; sur la frise, le même jalon, au mois du dépôt.
    const ac = screen.getByText("Produire une analyse fonctionnelle").closest("li") as HTMLElement;
    expect(within(ac).getByText("1 trace reliée")).toBeInTheDocument();
    // Degré de preuve : une seule preuve validée, c'est une preuve faible ; l'AC sans preuve validée n'est pas prouvé.
    expect(ac).toHaveTextContent("preuve faible (1 validée)");
    const other = screen.getByText("Réaliser un prototype").closest("li") as HTMLElement;
    expect(other).toHaveTextContent("non prouvé");
    expect(within(ac).getByRole("link", { name: "Schéma bloc de l'alimentation" })).toHaveAttribute("href", "/traces/t1");
    expect(within(ac).getByText("dans une preuve")).toBeInTheDocument();
    expect(within(ac).getByText("à contextualiser")).toBeInTheDocument();
    const frise = screen.getByRole("table", { name: /Frise du PAÉ/ });
    expect(within(frise).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["AC", "oct. 26"]);
    expect(within(frise).getByRole("link", { name: /Trace « Schéma bloc de l'alimentation » \(SAÉ 1\.01\), le 09\/10\/2026, utilisée dans une preuve/ })).toHaveAttribute(
      "href",
      "/traces/t1",
    );
    expect(screen.getByRole("link", { name: "page web (HTML)" })).toHaveAttribute("href", "/api/v1/portfolios/p1/export/?as=html");
    expect(screen.getByRole("link", { name: "texte (Markdown)" })).toHaveAttribute("href", "/api/v1/portfolios/p1/export/?as=markdown");
    expect(await screen.findByRole("link", { name: "Prototype de l'alimentation" })).toHaveAttribute("href", "/preuves/pr1");
    // L'étudiant coche une trace sous l'AC, en ajoute une de sa bibliothèque, les ordonne et nomme la preuve.
    await user.click(within(ac).getByRole("checkbox", { name: "Choisir « Schéma bloc de l'alimentation » pour une preuve" }));
    expect(screen.getByRole("status")).toHaveTextContent("1 trace choisie");
    const composer = screen.getByRole("form", { name: "Nouvelle preuve" });
    const library = within(composer).getByLabelText("Ajouter une trace de ma bibliothèque");
    expect(within(library).queryByRole("option", { name: /Prototype de l'alimentation/ })).not.toBeInTheDocument();
    await user.selectOptions(library, "t2");
    const chosen = within(composer).getByRole("list", { name: "Traces de la nouvelle preuve" });
    expect(within(chosen).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      expect.stringContaining("Prototype de l'alimentation"),
      expect.stringContaining("Mesure"),
    ]);
    expect(within(composer).getByLabelText("Titre de la preuve")).toHaveAttribute("placeholder", "Prototype de l'alimentation");
    await user.click(within(composer).getByRole("button", { name: "Monter « Mesure »" }));
    await user.type(within(composer).getByLabelText("Titre de la preuve"), "Alimentation mesurée");
    await user.click(within(composer).getByRole("button", { name: "Créer la preuve avec ces 2 traces" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Preuve : Prototype de l'alimentation" })).toBeInTheDocument();
    expect(body).toEqual({ portfolio: "p1", traces: ["t2", "t1"], title: "Alimentation mesurée" });
  });

  it("test_composer_retirer_et_tout_decocher", async () => {
    const user = userEvent.setup();
    let body: unknown;
    mockApi(student, {
      "POST /api/v1/proofs/": (config) => {
        body = config.data;
        return proof({ uuid: "pr1" });
      },
    });
    renderAt("/pae/p1");
    const box = await screen.findByRole("checkbox", { name: "Choisir « Schéma bloc de l'alimentation » pour une preuve" });
    const composer = screen.getByRole("form", { name: "Nouvelle preuve" });
    expect(within(composer).getByText("Aucune trace choisie.")).toBeInTheDocument();
    expect(within(composer).getByRole("button", { name: "Créer la preuve" })).toBeDisabled();
    await user.click(box);
    await user.click(within(composer).getByRole("button", { name: /^Retirer/ }));
    expect(box).not.toBeChecked();
    await user.click(box);
    await user.click(screen.getByRole("button", { name: "Tout décocher" }));
    expect(box).not.toBeChecked();
    expect(screen.queryByRole("button", { name: "Tout décocher" })).not.toBeInTheDocument();
    await user.click(box);
    await user.click(within(composer).getByRole("button", { name: "Créer la preuve" }));
    await vi.waitFor(() => expect(body).toEqual({ portfolio: "p1", traces: ["t1"] }));
  });

  it("test_cases_absentes_pour_qui_lit", async () => {
    mockApi(director, {}, { portfolio: detail({ can_edit: false }) });
    renderAt("/pae/p1");
    expect(await screen.findByRole("link", { name: "Schéma bloc de l'alimentation" })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Nouvelle preuve" })).not.toBeInTheDocument();
  });

  it("test_rediger_la_preuve", async () => {
    const user = userEvent.setup();
    let body: unknown;
    mockApi(student, {
      "PATCH /api/v1/proofs/pr1/": (config) => {
        body = config.data;
        return proof({ status: "complete", analysis: { why: "ondulation < 50 mV", how: "", mine: "" } });
      },
    });
    renderAt("/preuves/pr1");
    expect(await screen.findByText(/preuve incomplète/)).toBeInTheDocument();
    await user.click(await screen.findByRole("checkbox", { name: /AC11\.02/ }));
    await user.click(screen.getByRole("checkbox", { name: /CE1\.01/ }));
    await user.type(screen.getByRole("textbox", { name: "Pourquoi ce que j'ai fait est-il de qualité ?" }), "ondulation < 50 mV");
    await user.click(screen.getByRole("button", { name: "Enregistrer la preuve" }));
    expect(await screen.findByText("Preuve enregistrée.")).toBeInTheDocument();
    expect(body).toEqual({
      title: "Prototype de l'alimentation",
      traces: ["t1"],
      outcomes: ["o1", "o2"],
      components: [7],
      analysis: { why: "ondulation < 50 mV", how: "", mine: "" },
    });
  });

  it("test_preuve_de_plusieurs_traces", async () => {
    const user = userEvent.setup();
    let body: unknown;
    const mesure = { ...trace, uuid: "t2", title: "Mesure", situation: { uuid: "s2", title: "SAÉ 2.01", kind: "sae" as const } };
    mockApi(
      student,
      {
        "PATCH /api/v1/proofs/pr1/": (config) => {
          body = config.data;
          return proof({ title: "Alimentation mesurée", traces: [mesure, trace] });
        },
      },
      { proof: proof({ traces: [trace, mesure], situations: [trace.situation, mesure.situation] }) },
    );
    renderAt("/preuves/pr1");
    expect(await screen.findByRole("heading", { level: 2, name: "Les 2 traces" })).toBeInTheDocument();
    expect(screen.getByText(/Issue de : SAÉ 1\.01, SAÉ 2\.01/)).toBeInTheDocument();
    expect(screen.getByRole("article", { name: "Mesure" })).toHaveTextContent("2. Mesure");
    const traces = await screen.findByRole("group", { name: "Traces de la preuve" });
    await user.click(within(traces).getByRole("button", { name: "Retirer « Prototype de l'alimentation » de la preuve" }));
    expect(within(traces).getByRole("button", { name: "Retirer « Mesure » de la preuve" })).toBeDisabled();
    await user.selectOptions(within(traces).getByLabelText("Ajouter une trace de ma bibliothèque"), "t1");
    await user.click(within(traces).getByRole("button", { name: "Descendre « Mesure »" }));
    await user.click(within(traces).getByRole("button", { name: "Monter « Mesure »" }));
    const title = screen.getByRole("textbox", { name: "Titre de la preuve" });
    await user.clear(title);
    await user.type(title, "Alimentation mesurée");
    await user.click(screen.getByRole("button", { name: "Enregistrer la preuve" }));
    expect(await screen.findByText("Preuve enregistrée.")).toBeInTheDocument();
    expect(body).toMatchObject({ title: "Alimentation mesurée", traces: ["t2", "t1"] });
  });

  it("test_preuve_en_lecture_seule_pour_l_equipe", async () => {
    mockApi(director, {}, {
      proof: proof({ can_edit: false, can_submit: false, can_delete: false, analysis: { why: "mesures", how: "", mine: "" }, traces: [{ ...trace, can_edit: false }] }),
      portfolio: detail({ can_edit: false }),
    });
    renderAt("/preuves/pr1");
    expect(await screen.findByText("mesures")).toBeInTheDocument();
    expect(screen.getByText("AC11.01 — Produire une analyse fonctionnelle")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Enregistrer la preuve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retirer du PAÉ" })).not.toBeInTheDocument();
  });

  it("test_retirer_une_preuve_en_deux_temps", async () => {
    const user = userEvent.setup();
    const calls = mockApi(student, { "DELETE /api/v1/proofs/pr1/": () => null });
    renderAt("/preuves/pr1");
    await user.click(await screen.findByRole("button", { name: "Retirer du PAÉ" }));
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Confirmer le retrait" }));
    expect(await screen.findByRole("heading", { level: 1, name: "PAÉ Concevoir" })).toBeInTheDocument();
    expect(calls.some((c) => c.method === "DELETE" && c.url === "/api/v1/proofs/pr1/")).toBe(true);
  });

  it("test_trace_utiliser_comme_preuve", async () => {
    const user = userEvent.setup();
    let body: unknown;
    mockApi(
      student,
      {
        "POST /api/v1/proofs/": (config) => {
          body = config.data;
          return proof();
        },
      },
      { trace: { ...trace, uses: [{ proof: "old", portfolio: "p2", competence: "Vérifier" }] } },
    );
    renderAt("/traces/t1");
    expect(await screen.findByRole("link", { name: "Preuve dans le PAÉ Vérifier" })).toHaveAttribute("href", "/preuves/old");
    await user.selectOptions(await screen.findByLabelText("Utiliser comme preuve dans le PAÉ"), "p1");
    await user.click(screen.getByRole("button", { name: "Utiliser comme preuve" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Preuve : Prototype de l'alimentation" })).toBeInTheDocument();
    expect(body).toEqual({ portfolio: "p1", traces: ["t1"] });
  });

  it("test_bibliotheque_filtre_utilisation", async () => {
    const user = userEvent.setup();
    const calls = mockApi(student);
    renderAt("/bibliotheque");
    expect(await screen.findByText("preuve : Vérifier")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Utilisation"), "false");
    const last = () => calls.filter((c) => c.url === "/api/v1/traces/").at(-1);
    await vi.waitFor(() => expect(last()?.params).toEqual({ student: "me", used: false }));
  });
});

describe("Circuit d'une preuve", () => {
  beforeEach(() => vi.restoreAllMocks());

  const tp = { uuid: "tp", first_name: "Inès", last_name: "Bertrand" };
  const submittedEvent = { uuid: "e1", kind: "submitted" as const, actor: owner, comment: "", created_at: "2026-12-10T10:00:00Z" };
  const snapshot = {
    title: "Prototype de l'alimentation",
    analysis: { why: "ondulation < 50 mV", how: "calcul", mine: "seul" },
    outcomes: [{ code: "AC11.01", text: "Produire une analyse fonctionnelle" }],
    components: [],
    traces: [{ uuid: "t1", title: "Prototype de l'alimentation", situation: "SAÉ 1.01", captured_at: "2026-10-09T09:00:00Z", body: "", url: "", contextualization: {}, files: [] }],
  };

  it("test_soumettre_puis_retirer", async () => {
    const user = userEvent.setup();
    const submitted = proof({
      status: "complete",
      state: "submitted",
      state_changed_at: "2026-12-10T10:00:00Z",
      events: [submittedEvent],
      can_edit: false,
      can_submit: false,
      can_withdraw: true,
      can_delete: false,
    });
    const withdrawn = proof({ status: "complete", events: [submittedEvent, { ...submittedEvent, uuid: "e2", kind: "withdrawn" }], can_delete: false });
    const current: { proof: Proof } = { proof: proof({ status: "complete" }) };
    const calls = mockApi(
      student,
      {
        "POST /api/v1/proofs/pr1/submit/": () => (current.proof = submitted),
        "POST /api/v1/proofs/pr1/withdraw/": () => (current.proof = withdrawn),
        "GET /api/v1/proofs/pr1/history/": () => [{ ...submittedEvent, snapshot }],
      },
      current,
    );
    renderAt("/preuves/pr1");
    expect(await screen.findByText(/Quand la preuve est complète, soumettez-la/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Soumettre la preuve" }));
    expect(await screen.findByText(/En cours d'examen : elle n'est plus modifiable/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retirer du PAÉ" })).not.toBeInTheDocument();
    const history = await screen.findByText("Voir la version soumise");
    await user.click(history);
    expect(screen.getByText("ondulation < 50 mV", { selector: "dd" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retirer la soumission" }));
    await vi.waitFor(() => expect(calls.some((c) => c.url === "/api/v1/proofs/pr1/withdraw/")).toBe(true));
    expect(await screen.findByRole("button", { name: "Soumettre la preuve" })).toBeInTheDocument();
  });

  it("test_soumission_impossible_si_incomplete", async () => {
    mockApi(student, {}, { proof: proof({ status: "incomplete" }) });
    renderAt("/preuves/pr1");
    const button = await screen.findByRole("button", { name: "Soumettre la preuve" });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(/des traces toutes contextualisées, au moins un AC et les trois réponses/);
  });

  it("test_examiner_et_renvoyer", async () => {
    const user = userEvent.setup();
    let body: unknown;
    const current: { proof: Proof } = {
      proof: proof({ state: "submitted", events: [submittedEvent], can_edit: false, can_submit: false, can_review: true, can_delete: false }),
    };
    mockApi(
      director,
      {
        "POST /api/v1/proofs/pr1/review/": (config) => {
          body = config.data;
          return (current.proof = proof({ state: "rework", events: [submittedEvent, { ...submittedEvent, uuid: "e2", kind: "rework", actor: tp, comment: "Ajoute la courbe." }], can_edit: false, can_submit: false, can_delete: false }));
        },
        "GET /api/v1/proofs/pr1/history/": () => [{ ...submittedEvent, snapshot }],
      },
      current,
    );
    renderAt("/preuves/pr1");
    const form = await screen.findByRole("form", { name: "Examiner la preuve" });
    expect(screen.getByText(/Soumise le 10\/12\/2026, en attente d'examen/)).toBeInTheDocument();
    const save = within(form).getByRole("button", { name: "Enregistrer la décision" });
    expect(save).toBeDisabled();
    await user.click(within(form).getByRole("radio", { name: "À retravailler" }));
    expect(save).toBeDisabled(); // le motif est obligatoire
    await user.type(within(form).getByRole("textbox", { name: "Ce qu'il faut retravailler (obligatoire)" }), "Ajoute la courbe.");
    await user.click(save);
    expect(await screen.findByText(/Renvoyée à retravailler par Inès Bertrand le/)).toBeInTheDocument();
    expect(screen.getByText("Ajoute la courbe.", { selector: "blockquote" })).toBeInTheDocument();
    expect(body).toEqual({ decision: "rework", comment: "Ajoute la courbe." });
    expect(screen.queryByRole("form", { name: "Examiner la preuve" })).not.toBeInTheDocument();
  });

  it("test_valider_et_etats_vus_de_l_equipe", async () => {
    const user = userEvent.setup();
    const current: { proof: Proof } = {
      proof: proof({ state: "submitted", events: [submittedEvent], can_edit: false, can_submit: false, can_review: true, can_delete: false }),
    };
    const validated = proof({ state: "validated", events: [submittedEvent, { ...submittedEvent, uuid: "e2", kind: "validated", actor: tp, comment: "" }], can_edit: false, can_submit: false, can_delete: false });
    mockApi(
      director,
      {
        "POST /api/v1/proofs/pr1/review/": () => (current.proof = validated),
        "GET /api/v1/proofs/pr1/history/": () => [],
      },
      current,
    );
    renderAt("/preuves/pr1");
    const form = await screen.findByRole("form", { name: "Examiner la preuve" });
    await user.click(within(form).getByRole("radio", { name: "Valider" }));
    await user.click(within(form).getByRole("button", { name: "Enregistrer la décision" }));
    expect(await screen.findByText(/Validée par Inès Bertrand le/)).toBeInTheDocument();
  });

  it("test_devalider_une_preuve_validee", async () => {
    const user = userEvent.setup();
    let body: unknown;
    const validatedEvent = { ...submittedEvent, uuid: "e2", kind: "validated" as const, actor: tp, comment: "" };
    const current: { proof: Proof } = {
      proof: proof({ state: "validated", events: [submittedEvent, validatedEvent], can_edit: false, can_submit: false, can_revoke: true, can_delete: false }),
    };
    mockApi(
      director,
      {
        "POST /api/v1/proofs/pr1/revoke/": (config) => {
          body = config.data;
          const revoked = { ...submittedEvent, uuid: "e3", kind: "revoked" as const, actor: tp, comment: "Protocole non respecté." };
          return (current.proof = proof({ state: "rework", events: [submittedEvent, validatedEvent, revoked], can_edit: false, can_submit: false, can_delete: false }));
        },
        "GET /api/v1/proofs/pr1/history/": () => [],
      },
      current,
    );
    renderAt("/preuves/pr1");
    await user.click(await screen.findByRole("button", { name: "Dévalider la preuve" }));
    const form = screen.getByRole("form", { name: "Dévalider la preuve" });
    const confirm = within(form).getByRole("button", { name: "Dévalider" });
    expect(confirm).toBeDisabled(); // le motif est obligatoire
    await user.type(within(form).getByRole("textbox", { name: "Pourquoi (obligatoire)" }), "Protocole non respecté.");
    await user.click(confirm);
    expect(await screen.findByText(/Dévalidée par Inès Bertrand le/)).toBeInTheDocument();
    expect(screen.getByText("Protocole non respecté.", { selector: "blockquote" })).toBeInTheDocument();
    expect(body).toEqual({ comment: "Protocole non respecté." });
    expect(screen.queryByRole("button", { name: "Dévalider la preuve" })).not.toBeInTheDocument();
  });

  it("test_brouillon_vu_de_l_equipe_et_message_a_retravailler", async () => {
    mockApi(director, {}, { proof: proof({ can_edit: false, can_submit: false, can_delete: false }) });
    const { unmount } = renderAt("/preuves/pr1");
    expect(await screen.findByText("L'étudiant n'a pas encore soumis cette preuve.")).toBeInTheDocument();
    unmount();
    vi.restoreAllMocks();
    const rework = { ...submittedEvent, uuid: "e2", kind: "rework" as const, actor: tp, comment: "Précise ta part." };
    mockApi(student, { "GET /api/v1/proofs/pr1/history/": () => [] }, { proof: proof({ state: "rework", events: [submittedEvent, rework], can_delete: false }) });
    renderAt("/preuves/pr1");
    expect(await screen.findByText(/modifiez-la, puis soumettez-la à nouveau/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Soumettre à nouveau" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Examen/ })).toHaveTextContent("à retravailler");
  });
});
