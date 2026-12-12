import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Me, Proof } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const teacher: Me = {
  uuid: "tp",
  username: "demo.tp301",
  first_name: "Inès",
  last_name: "Bertrand",
  email: "ines@example.org",
  is_student: false,
  dev_login: false,
  tracks: [],
  roles: [{ role: "situation_teacher", department: "GEII", scope_type: "situation", scope_id: "s1" }],
  departments: [],
};
const nathan = { uuid: "nathan", first_name: "Nathan", last_name: "Lambert" };

function proof(uuid: string, title: string, overrides: Partial<Proof> = {}): Proof {
  return {
    uuid,
    portfolio: "pf1",
    competence: { uuid: "c2", number: 2, short_name: "Vérifier", name: "Vérifier la partie GEII" },
    student: nathan,
    title,
    traces: [],
    situations: [
      { uuid: "s1", title: "SAÉ 3.01", kind: "sae" },
      { uuid: "s2", title: "SAÉ 3.02", kind: "sae" },
    ],
    outcomes: [],
    components: [],
    analysis: { why: "", how: "", mine: "" },
    status: "complete",
    order: 0,
    created_at: "2026-11-02T10:00:00Z",
    updated_at: "2026-11-02T10:00:00Z",
    can_edit: false,
    state: "submitted",
    state_changed_at: "2026-12-10T10:00:00Z",
    events: [],
    can_submit: false,
    can_withdraw: false,
    can_review: true,
    can_revoke: false,
    can_delete: false,
    ...overrides,
  };
}

const page = (results: unknown[], extra: object = {}) => ({ count: results.length, next: null, previous: null, results, ...extra });

function mockApi(groups: unknown[], list: (params: Record<string, unknown>) => unknown) {
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    switch (config.url) {
      case "/api/v1/me":
        return { data: teacher };
      case "/api/v1/me/groups":
        return { data: groups };
      case "/api/v1/proofs/":
        return { data: list((config.params ?? {}) as Record<string, unknown>) };
      case "/api/v1/regressions/":
        return { data: page([]) };
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

const td3 = { id: 3, name: "TD3", kind: "td", semester: { id: 1, label: "S3" } };
const queue = (calls: RequestConfig[]) => calls.filter((c) => c.url === "/api/v1/proofs/" && (c.params as { page?: number })?.page !== undefined);

describe("Preuves à examiner", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_file_par_defaut_et_filtres", async () => {
    const user = userEvent.setup();
    const calls = mockApi([td3], (params) =>
      params.page === 2 ? page([proof("p2", "Choix du microcontrôleur")], { previous: "x" }) : page([proof("p1", "Vérifier la station")], { count: 2, next: "x" }),
    );
    renderAt("/preuves-a-examiner");
    expect(await screen.findByRole("heading", { level: 1, name: "Preuves à examiner" })).toBeInTheDocument();
    const table = await screen.findByRole("table");
    const row = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(within(row).getByRole("link", { name: "Vérifier la station" })).toHaveAttribute("href", "/preuves/p1");
    expect(within(row).getByRole("link", { name: "Nathan Lambert" })).toHaveAttribute("href", "/etudiants/nathan");
    expect(row).toHaveTextContent("SAÉ 3.01, SAÉ 3.02");
    expect(row).toHaveTextContent("10/12/2026");
    expect(row).toHaveTextContent("à vous de l'examiner");
    expect(queue(calls).at(-1)?.params).toEqual({ state: "submitted", followed: true, page: 1 });
    // Lien de navigation, avec le nombre de preuves à examiner.
    expect(screen.getByRole("link", { name: /^Preuves/ })).toHaveTextContent("Preuves 2 à examiner");

    await user.click(screen.getByRole("button", { name: "Page suivante" }));
    expect(await screen.findByRole("link", { name: "Choix du microcontrôleur" })).toBeInTheDocument();
    expect(queue(calls).at(-1)?.params).toEqual({ state: "submitted", followed: true, page: 2 });

    await user.click(screen.getByRole("checkbox", { name: "Seulement les étudiants de mes groupes" }));
    await user.click(screen.getByRole("checkbox", { name: "Seulement celles que je peux valider" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "État" }), "");
    await vi.waitFor(() => expect(queue(calls).at(-1)?.params).toEqual({ reviewable: true, page: 1 }));
  });

  it("test_sans_groupe_ni_resultat", async () => {
    mockApi([], () => page([]));
    renderAt("/preuves-a-examiner");
    const hint = await screen.findByText(/Vous ne suivez encore aucun groupe/);
    expect(within(hint).getByRole("link", { name: "Mes groupes" })).toHaveAttribute("href", "/mes-groupes");
    expect(await screen.findByText("Aucune preuve ne correspond à ces filtres.")).toBeInTheDocument();
  });

  it("test_erreur_de_chargement", async () => {
    mockApi([td3], () => {
      throw httpError(500, {});
    });
    renderAt("/preuves-a-examiner");
    // Une nouvelle tentative a lieu avant l'erreur (retry: 1).
    expect(await screen.findByText("Impossible de charger les preuves.", {}, { timeout: 4000 })).toBeInTheDocument();
  });
});
