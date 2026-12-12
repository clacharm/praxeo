import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { FinalPortfolio, FinalRequest, FinalRosterEntry, FinalTarget, Me } from "../lib/api/generated/model";
import { formatDeadline } from "../lib/finals";
import { http } from "../lib/http";
import type { RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const student: Me = {
  uuid: "s1",
  username: "p99000001",
  first_name: "Chloé",
  last_name: "Martin",
  email: "",
  is_student: true,
  dev_login: false,
  tracks: [],
  roles: [],
  departments: [],
};
const referent: Me = { ...student, uuid: "t1", is_student: false, roles: [{ role: "pae_referent", department: "GEII", scope_type: "", scope_id: "" }] };
const director: Me = { ...referent, roles: [{ role: "director", department: "GEII", scope_type: "", scope_id: "" }] };

const competence = (n: number) => ({ uuid: `c${n}`, number: n, short_name: `C${n}`, name: `Compétence ${n} (intitulé)`, track: null });
const later = "2027-01-15T22:59:00Z";
const past = "2026-12-01T22:59:00Z";

function final(extra: Partial<FinalPortfolio> = {}): FinalPortfolio {
  return {
    uuid: "f1",
    request: { uuid: "r1", title: "PAÉ final", instructions: "Une page par compétence.", due_at: later },
    student: { uuid: "s1", first_name: "Chloé", last_name: "Martin" },
    state: "draft",
    submitted_at: null,
    extended_until: null,
    deadline: later,
    is_open: true,
    parts: [
      { competence: competence(2), order: 0, text: "", updated_at: "2026-12-12T10:00:00Z" },
      { competence: competence(4), order: 1, text: "Déjà écrit.", updated_at: "2026-12-12T10:00:00Z" },
    ],
    events: [],
    can_edit: true,
    can_unlock: false,
    ...extra,
  };
}

const request: FinalRequest = {
  uuid: "r1",
  semester: "sem3",
  semester_label: "GEII S3 2026-2027",
  title: "PAÉ final",
  instructions: "",
  competences: [],
  competence_details: [competence(2), competence(4)],
  due_at: past,
  can_edit: false,
  created_at: "2026-11-01T10:00:00Z",
};

const roster: FinalRosterEntry[] = [
  { student: { uuid: "s1", first_name: "Chloé", last_name: "Martin" }, final: "f1", status: "submitted", submitted_at: past, deadline: past, late: false, can_unlock: true },
  { student: { uuid: "s2", first_name: "Hugo", last_name: "Petit" }, final: null, status: "not_started", submitted_at: null, deadline: past, late: true, can_unlock: true },
];

const targets: FinalTarget[] = [{ semester: "sem3", name: "GEII S3 2026-2027", competences: [1, 2, 3, 4].map(competence) }];

function mockApi(me: Me, state: { final?: FinalPortfolio } = {}) {
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    const post = config.method?.toUpperCase() === "POST";
    if (config.url === "/api/v1/me") return { data: me };
    if (config.url === "/api/v1/finals/" && !post) return { data: state.final ? [state.final] : [] };
    if (config.url === "/api/v1/finals/f1/") return { data: state.final };
    if (config.url === "/api/v1/finals/f1/save-part/" && state.final) {
      const { competence: c, text } = config.data as { competence: string; text: string };
      state.final = { ...state.final, parts: state.final.parts.map((p) => (p.competence.uuid === c ? { ...p, text } : p)) };
      return { data: state.final };
    }
    if (config.url === "/api/v1/finals/f1/submit/" && state.final) {
      state.final = { ...state.final, state: "submitted", submitted_at: "2026-12-12T15:00:00Z", can_edit: false };
      return { data: state.final };
    }
    if (config.url === "/api/v1/final-requests/" && !post) return { data: [request] };
    if (config.url === "/api/v1/final-requests/r1/roster/") return { data: roster };
    if (config.url === "/api/v1/final-requests/targets/") return { data: me === director ? targets : [] };
    return { data: state.final ?? {} };
  });
  return calls;
}

const posted = (calls: RequestConfig[], url: string) => calls.find((c) => c.url === url && c.method?.toUpperCase() === "POST")?.data;

beforeEach(() => vi.restoreAllMocks());

describe("PAÉ final", () => {
  it("test_l_etudiant_redige_puis_remet", async () => {
    const user = userEvent.setup();
    const calls = mockApi(student, { final: final() });
    renderAt("/pae-final");
    const nav = await screen.findByRole("navigation", { name: "Navigation principale" });
    expect(await within(nav).findByRole("link", { name: "PAÉ final" })).toHaveAttribute("href", "/pae-final");

    const doc = await screen.findByRole("article", { name: "PAÉ final" });
    expect(within(doc).getByText("Une page par compétence.")).toBeInTheDocument();
    expect(within(doc).getByText(/À remettre avant le/)).toBeInTheDocument();
    expect(within(doc).getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["Consignes", "Compétence 2 : C2", "Compétence 4 : C4"]);

    await user.type(within(doc).getByLabelText("Texte de la partie Compétence 2 : C2"), "Ma démarche.");
    await user.click(within(doc).getAllByRole("button", { name: "Enregistrer la partie" })[0] as HTMLElement);
    expect(posted(calls, "/api/v1/finals/f1/save-part/")).toEqual({ competence: "c2", text: "Ma démarche." });
    expect(await within(doc).findByText("Partie enregistrée")).toBeInTheDocument();

    // Remise en deux temps.
    await user.click(within(doc).getByRole("button", { name: "Remettre mon PAÉ final" }));
    await user.click(within(doc).getByRole("button", { name: "Annuler" }));
    await user.click(within(doc).getByRole("button", { name: "Remettre mon PAÉ final" }));
    await user.click(within(doc).getByRole("button", { name: "Confirmer la remise" }));
    expect(await within(doc).findByText(/^Remis le 12\/12\/2026/)).toBeInTheDocument();
    expect(within(doc).queryByRole("textbox")).not.toBeInTheDocument();
    expect(within(doc).getByText("Ma démarche.")).toBeInTheDocument();
  });

  it("test_echeance_passee_et_aucune_demande", async () => {
    mockApi(student, {
      final: final({
        is_open: false,
        can_edit: false,
        deadline: past,
        events: [{ kind: "unlocked", author: { uuid: "t1", first_name: "Hélène", last_name: "Mercier" }, at: "2026-11-20T10:00:00Z", until: past, comment: "Arrêt maladie" }],
      }),
    });
    renderAt("/pae-final");
    expect(await screen.findByText(/Demandez à votre référent PAÉ de débloquer/)).toBeInTheDocument();
    expect(screen.getByText(/, par Hélène Mercier : Arrêt maladie$/)).toBeInTheDocument();
    expect(screen.getByText("Partie pas encore rédigée.")).toBeInTheDocument();
    vi.restoreAllMocks();

    mockApi(student);
    renderAt("/pae-final");
    expect(await screen.findByText("Aucun PAÉ final ne vous est demandé pour l'instant.")).toBeInTheDocument();
  });

  it("test_le_referent_suit_et_debloque", async () => {
    const user = userEvent.setup();
    const calls = mockApi(referent, { final: final({ state: "submitted", submitted_at: past, can_edit: false, can_unlock: true }) });
    renderAt("/pae-final");
    const card = await screen.findByRole("article", { name: "PAÉ final, GEII S3 2026-2027" });
    expect(within(card).getByText(`Échéance le ${formatDeadline(past)}. Compétences demandées : 2. C2, 4. C4.`)).toBeInTheDocument();
    expect(await within(card).findByText("1 remis sur 2, 1 en retard.")).toBeInTheDocument();
    expect(within(card).getByText("en retard").closest("tr")).toHaveTextContent("Hugo Petit");
    expect(within(card).getByRole("link", { name: "Chloé Martin" })).toHaveAttribute("href", "/pae-final/f1");
    expect(screen.queryByRole("form", { name: "Demander un PAÉ final" })).not.toBeInTheDocument();

    await user.click(within(card).getByRole("button", { name: "Débloquer Hugo Petit" }));
    const form = within(card).getByRole("form", { name: "Débloquer le PAÉ final de Hugo Petit" });
    const submit = within(form).getByRole("button", { name: "Débloquer" });
    expect(submit).toBeDisabled();
    await user.type(within(form).getByLabelText("Nouvelle échéance"), "2027-01-20");
    await user.type(within(form).getByLabelText("Motif (facultatif)"), "Stage à l'étranger");
    await user.click(submit);
    expect(posted(calls, "/api/v1/final-requests/r1/unlock/")).toEqual({
      student: "s2",
      until: new Date("2027-01-20T23:59:00").toISOString(),
      comment: "Stage à l'étranger",
    });

    // Le document d'un étudiant, lu par l'équipe, se débloque aussi depuis sa page.
    await user.click(within(card).getByRole("link", { name: "Chloé Martin" }));
    const doc = await screen.findByRole("article", { name: "PAÉ final de Chloé Martin" });
    await user.click(within(doc).getByRole("button", { name: "Débloquer ce PAÉ final" }));
    await user.click(within(doc).getByRole("button", { name: "Annuler" }));
    await user.click(within(doc).getByRole("button", { name: "Débloquer ce PAÉ final" }));
    await user.type(within(doc).getByLabelText("Nouvelle échéance"), "2027-01-20");
    await user.click(within(doc).getByRole("button", { name: "Débloquer" }));
    expect(posted(calls, "/api/v1/finals/f1/unlock/")).toMatchObject({ comment: "" });
  });

  it("test_le_directeur_demande_une_partie_des_competences", async () => {
    const user = userEvent.setup();
    const calls = mockApi(director);
    renderAt("/pae-final");
    const form = await screen.findByRole("form", { name: "Demander un PAÉ final" });
    await user.selectOptions(within(form).getByLabelText("Semestre"), "sem3");
    expect(within(form).getByRole("group", { name: "Compétences demandées (4/4)" })).toBeInTheDocument();
    await user.click(within(form).getByRole("checkbox", { name: "1. C1" }));
    await user.click(within(form).getByRole("checkbox", { name: "3. C3" }));
    expect(within(form).getByRole("group", { name: "Compétences demandées (2/4)" })).toBeInTheDocument();
    await user.click(within(form).getByRole("checkbox", { name: "3. C3" }));
    await user.type(within(form).getByLabelText("Échéance (23 h 59)"), "2027-06-05");
    await user.type(within(form).getByLabelText("Consignes (facultatives)"), "BUT2 : trois compétences sur quatre.");
    await user.click(within(form).getByRole("button", { name: "Demander le PAÉ final" }));
    expect(posted(calls, "/api/v1/final-requests/")).toEqual({
      semester: "sem3",
      competences: ["c2", "c4", "c3"],
      due_at: new Date("2027-06-05T23:59:00").toISOString(),
      title: "PAÉ final",
      instructions: "BUT2 : trois compétences sur quatre.",
    });
  });
});
