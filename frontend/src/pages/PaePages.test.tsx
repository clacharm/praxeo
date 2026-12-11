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
      { uuid: "o1", code: "AC11.01", text: "Produire une analyse fonctionnelle", level: 1, proof_count: 1, traces: [trace1], current: null, validations: [], positioning: null, axes: [] },
      { uuid: "o2", code: "AC11.02", text: "Réaliser un prototype", level: 1, proof_count: 0, traces: [], current: null, validations: [], positioning: null, axes: [] },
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
      proof: proof({ can_edit: false, analysis: { why: "mesures", how: "", mine: "" }, traces: [{ ...trace, can_edit: false }] }),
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
