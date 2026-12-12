import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Me, Proof, RosterEntry, Situation, Trace } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const teacher: Me = {
  uuid: "t1",
  username: "c.dumas",
  first_name: "Claire",
  last_name: "Dumas",
  email: "",
  is_student: false,
  dev_login: false,
  tracks: [],
  roles: [{ role: "competence_lead", department: "GEII", scope_type: "competence", scope_id: "c2" }],
  departments: [],
};
const student: Me = { ...teacher, uuid: "nathan", is_student: true, roles: [], first_name: "Nathan", last_name: "Lambert" };

function sae(overrides: Partial<Situation> = {}): Situation {
  return {
    uuid: "x1",
    kind: "sae",
    origin: "institutional",
    department: "GEII",
    semester: "sem3",
    semester_label: "S3 · 2026-2027",
    owner: null,
    title: "SAÉ 3.01",
    description: "Station de mesure.",
    starts_on: null,
    ends_on: null,
    targeted_outcomes: ["o1", "o2"],
    outcomes: [
      { uuid: "o1", code: "AC21.01", text: "Proposer des solutions" },
      { uuid: "o2", code: "AC22.01", text: "Identifier les tests" },
    ],
    audience: { groups: [{ uuid: "g1", name: "TP3A" }], students: [{ uuid: "theo", first_name: "Théo", last_name: "Martin" }] },
    can_edit: false,
    ...overrides,
  };
}

const nathan = { uuid: "nathan", first_name: "Nathan", last_name: "Lambert" };
const theo = { uuid: "theo", first_name: "Théo", last_name: "Martin" };
const roster: RosterEntry[] = [
  { student: nathan, assessment: { uuid: "a1", published_at: "2026-12-04T10:00:00Z" }, groups: ["TD3", "TP3A"], trace_count: 4, contextualized_count: 3, proof_count: 2, positioned_count: 2, last_deposit: "2026-12-03T10:00:00Z" },
  { student: theo, assessment: null, groups: ["TD3", "TP3B"], trace_count: 0, contextualized_count: 0, proof_count: 0, positioned_count: 0, last_deposit: null },
];

function trace(uuid: string, title: string, owner: typeof nathan, created_at: string): Trace {
  return {
    uuid,
    kind: "text",
    title,
    body: "",
    url: "",
    captured_at: created_at,
    situation: { uuid: "x1", title: "SAÉ 3.01", kind: "sae" },
    owner,
    files: [],
    contextualization: {},
    context_status: "done",
    created_at,
    updated_at: created_at,
    can_edit: false,
    outcomes: [],
    components: [],
    professional_situations: [],
    uses: [],
  };
}
const curve = trace("t1", "Courbe sur 24 h", nathan, "2026-12-03T10:00:00Z");
const plan = trace("t2", "Plan de tests", nathan, "2026-10-20T10:00:00Z");
const proof: Proof = {
  uuid: "p1",
  portfolio: "pf1",
  competence: { uuid: "c2", number: 2, short_name: "Vérifier", name: "Vérifier la partie GEII" },
  student: nathan,
  title: plan.title,
  traces: [plan],
  situations: [plan.situation],
  outcomes: [],
  components: [],
  analysis: { why: "", how: "", mine: "" },
  status: "complete",
  order: 0,
  created_at: "2026-11-02T10:00:00Z",
  updated_at: "2026-11-02T10:00:00Z",
  can_edit: false,
  state: "draft",
  state_changed_at: null,
  events: [],
  can_submit: false,
  can_withdraw: false,
  can_review: false,
  can_revoke: false,
  can_delete: false,
};

const colleagues = [
  { uuid: "u-ines", first_name: "Inès", last_name: "Bertrand" },
  { uuid: "u-paul", first_name: "Paul", last_name: "Roche" },
];

const page = (results: unknown[]) => ({ data: { count: results.length, next: null, previous: null, results } });

function mockApi(me: Me, situation: Situation, followed: string[] = []) {
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    switch (config.url) {
      case "/api/v1/situations/x1/teachers/":
        if (config.method?.toUpperCase() === "PUT") {
          const ids = (config.data as { teachers: string[] }).teachers;
          return { data: { teachers: colleagues.filter((c) => ids.includes(c.uuid)), candidates: colleagues.filter((c) => !ids.includes(c.uuid)) } };
        }
        return { data: { teachers: [colleagues[0]], candidates: situation.can_edit ? [colleagues[1]] : [] } };
      case "/api/v1/me/groups":
        return { data: followed.map((name) => ({ uuid: name, kind: "tp", name, semester: "sem3", semester_label: "S3" })) };
      case "/api/v1/me":
        return { data: me };
      case "/api/v1/situations/x1/":
        return { data: situation };
      case "/api/v1/assessments/roster/":
        if (me.is_student) throw httpError(403, { detail: "Réservé." });
        return { data: roster };
      case "/api/v1/proofs/":
        return page([proof]);
      case "/api/v1/traces/":
        return page([curve, plan]);
      case "/api/v1/semesters/":
      case "/api/v1/positionings/":
      case "/api/v1/assessments/":
        return page([]);
    }
    throw httpError(404, { detail: "Introuvable." });
  });
}

const tabNames = () => screen.getAllByRole("tab").map((t) => t.textContent);

describe("onglets d'une situation", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_vue_de_l_architecte", async () => {
    const user = userEvent.setup();
    mockApi(teacher, sae({ can_edit: true }));
    renderAt("/situations/x1?onglet=etudiants");
    expect(await screen.findByRole("tab", { name: "Étudiants", selected: true })).toBeInTheDocument();
    expect(tabNames()).toEqual(["Présentation", "Étudiants", "Évaluation", "Équipes", "Derniers dépôts", "Suivi", "Configuration"]);
    const panel = screen.getByRole("tabpanel");
    expect(panel).toHaveTextContent("Public choisi : groupes TP3A et 1 étudiant ajouté un par un.");
    await user.click(within(panel).getByRole("button", { name: "Modifier le public" }));
    expect(screen.getByRole("tab", { name: "Configuration" })).toHaveAttribute("aria-selected", "true");
  });

  it("test_vue_des_enseignants_et_filtre_commun", async () => {
    const user = userEvent.setup();
    mockApi(teacher, sae());
    renderAt("/situations/x1?onglet=evaluation");
    const panel = await screen.findByRole("tabpanel", { name: "Évaluation" });
    expect(tabNames()).toEqual(["Présentation", "Évaluation", "Équipes", "Derniers dépôts", "Suivi"]);
    expect(within(panel).getByText("publiée")).toBeInTheDocument();
    expect(within(panel).getByText("à évaluer")).toBeInTheDocument();

    // Le filtre suit d'un onglet à l'autre.
    await user.selectOptions(within(panel).getByLabelText("Groupe"), "TP3B");
    expect(within(panel).getByRole("status")).toHaveTextContent("1 sur 2 étudiants");
    expect(within(panel).queryByRole("link", { name: "Lambert Nathan" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Suivi" }));
    const tracking = screen.getByRole("tabpanel", { name: "Suivi" });
    expect(within(tracking).getByLabelText("Groupe")).toHaveValue("TP3B");
    expect(within(tracking).getByText("1 étudiant n'a encore rien déposé.")).toBeInTheDocument();
    await user.selectOptions(within(tracking).getByLabelText("Groupe"), "");
    await user.type(within(tracking).getByLabelText("Nom ou prénom"), "nath");
    const rows = within(tracking).getAllByRole("row");
    expect(rows).toHaveLength(2);
    expect(rows[1]).toHaveTextContent("Lambert Nathan");
    expect(rows[1]).toHaveTextContent("3 / 4");
    expect(rows[1]).toHaveTextContent("2 / 2");
    expect(rows[1]).toHaveTextContent("03/12/2026");
  });

  it("test_filtre_par_defaut_sur_mes_groupes", async () => {
    const user = userEvent.setup();
    mockApi(teacher, sae(), ["TP3B"]);
    renderAt("/situations/x1?onglet=suivi");
    const panel = await screen.findByRole("tabpanel", { name: "Suivi" });
    expect(await within(panel).findByRole("option", { name: "Mes groupes (TP3B)" })).toBeInTheDocument();
    expect(within(panel).getByLabelText("Groupe")).toHaveValue("mes-groupes");
    expect(within(panel).getByRole("status")).toHaveTextContent("1 sur 2 étudiants");
    expect(within(panel).getByRole("link", { name: "Changer mes groupes" })).toHaveAttribute("href", "/mes-groupes");
    await user.selectOptions(within(panel).getByLabelText("Groupe"), "");
    expect(within(panel).getByLabelText("Groupe")).toHaveValue("");
    expect(within(panel).getByRole("status")).toHaveTextContent("2 étudiants");
  });

  it("test_equipe_enseignante_composee_par_l_architecte", async () => {
    const user = userEvent.setup();
    mockApi(teacher, sae({ can_edit: true }));
    renderAt("/situations/x1");
    expect(await screen.findByRole("region", { name: "Équipe enseignante" })).toHaveTextContent("Inès Bertrand");
    await user.click(screen.getByRole("tab", { name: "Configuration" }));
    const team = await screen.findByRole("region", { name: "Équipe enseignante" });
    await user.selectOptions(within(team).getByLabelText("Ajouter un collègue"), "u-paul");
    await user.click(within(team).getByRole("button", { name: "Ajouter à l'équipe" }));
    expect(await within(team).findByRole("button", { name: "Retirer Paul Roche" })).toBeInTheDocument();
    await user.click(within(team).getByRole("button", { name: "Retirer Inès Bertrand" }));
    await vi.waitFor(() => expect(within(team).queryByText("Inès Bertrand")).not.toBeInTheDocument());
  });

  it("test_liens_vers_l_evaluation_et_la_fiche", async () => {
    mockApi(teacher, sae());
    renderAt("/situations/x1?onglet=suivi");
    const panel = await screen.findByRole("tabpanel", { name: "Suivi" });
    expect(within(panel).getByRole("link", { name: "Évaluer Théo Martin" })).toHaveAttribute("href", "/situations/x1/evaluations/theo");
    expect(within(panel).getByRole("link", { name: "Carnet de Théo Martin" })).toHaveAttribute("href", "/situations/x1/carnets/theo");
    expect(within(panel).getByRole("link", { name: "Fiche et PAÉ de Théo Martin" })).toHaveAttribute("href", "/etudiants/theo");
    expect(screen.queryByRole("tab", { name: "Configuration" })).not.toBeInTheDocument();
  });

  it("test_derniers_depots_avec_ou_sans_traces", async () => {
    const user = userEvent.setup();
    mockApi(teacher, sae());
    renderAt("/situations/x1?onglet=depots");
    const list = await screen.findByRole("list", { name: "Derniers dépôts" });
    expect(within(list).getAllByRole("link").map((a) => a.textContent)).toEqual(["Plan de tests"]);
    expect(within(list).getByRole("link")).toHaveAttribute("href", "/preuves/p1");
    await user.click(screen.getByRole("checkbox", { name: "Afficher aussi les traces" }));
    expect(await within(list).findByRole("link", { name: "Courbe sur 24 h" })).toHaveAttribute("href", "/traces/t1");
    expect(within(list).getAllByRole("link").map((a) => a.textContent)).toEqual(["Courbe sur 24 h", "Plan de tests", "Plan de tests"]);
    // Limité à Théo, qui n'a rien déposé.
    await user.type(screen.getByLabelText("Nom ou prénom"), "théo");
    expect(screen.getByText("Aucun dépôt pour ces étudiants.")).toBeInTheDocument();
  });

  it("test_vue_etudiant_et_clavier", async () => {
    const user = userEvent.setup();
    mockApi(student, sae());
    renderAt("/situations/x1");
    const first = await screen.findByRole("tab", { name: "Présentation", selected: true });
    expect(tabNames()).toEqual(["Présentation", "Mes traces", "Mon équipe", "Mon carnet", "Mon évaluation"]);
    expect(screen.getAllByRole("link", { name: "Mon PAÉ" })[0]).toHaveAttribute("href", "/pae");
    first.focus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Mes traces" })).toHaveFocus();
    expect(await screen.findByRole("link", { name: "Voir mon PAÉ" })).toHaveAttribute("href", "/pae");
    expect(screen.getByRole("link", { name: "Courbe sur 24 h" })).toBeInTheDocument();
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Mon évaluation" })).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Présentation" })).toHaveFocus();
    await user.keyboard("{ArrowLeft}{Home}");
    expect(screen.getByRole("tab", { name: "Présentation" })).toHaveAttribute("aria-selected", "true");
  });
});
