import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Me, Portfolio, Trace } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const student: Me = {
  uuid: "me",
  username: "p99000201",
  first_name: "Nathan",
  last_name: "Lambert",
  email: "nathan@example.org",
  is_student: true,
  dev_login: false,
  tracks: [],
  roles: [],
  departments: [],
};
const lead: Me = {
  ...student,
  uuid: "lead",
  first_name: "Claire",
  is_student: false,
  roles: [{ role: "situation_lead", department: "GEII", scope_type: "situation", scope_id: "s1" }],
  departments: [],
};
const owner = { uuid: "me", first_name: "Nathan", last_name: "Lambert" };
const portfolio: Portfolio = {
  uuid: "p1",
  student: owner,
  competence: { uuid: "c2", number: 2, short_name: "Vérifier", name: "Vérifier la partie GEII d'un système" },
  level: 2,
  proof_count: 2,
  complete_count: 1,
  validated_count: 0,
  outcome_count: 4,
  proven_outcome_count: 2,
};
function trace(n: number): Trace {
  return {
    uuid: `t${n}`,
    kind: "text",
    title: `Trace ${n}`,
    body: "",
    url: "",
    captured_at: "2026-10-09T09:00:00Z",
    situation: { uuid: "s1", title: "SAÉ 3.01", kind: "sae" },
    owner,
    files: [],
    contextualization: {},
    context_status: "to_contextualize",
    created_at: "2026-10-09T09:00:00Z",
    updated_at: "2026-10-09T09:00:00Z",
    can_edit: true,
    outcomes: [],
    components: [],
    professional_situations: [],
    uses: [],
  };
}
const page = (results: unknown[]) => ({ data: { count: results.length, next: null, previous: null, results } });

function mockApi(me: Me) {
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    switch (config.url) {
      case "/api/v1/me":
        return { data: me };
      case "/api/v1/health":
        return { data: { status: "ok", database: "ok" } };
      case "/api/v1/portfolios/":
        return page([portfolio]);
      case "/api/v1/traces/":
        return page([1, 2, 3, 4, 5].map(trace));
      case "/api/v1/situations/":
        return page([{ uuid: "s1", title: "SAÉ 3.01 — Station de mesure" }]);
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

describe("accueil", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_accueil_etudiant", async () => {
    const user = userEvent.setup();
    const calls = mockApi(student);
    renderAt("/");
    expect(await screen.findByRole("heading", { level: 1, name: "Bonjour Nathan" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Vérifier" })).toHaveAttribute("href", "/pae/p1");
    const latest = screen.getByRole("region", { name: "Dernières traces" });
    expect(within(latest).getAllByRole("link").map((a) => a.textContent)).toEqual(["Trace 1", "Trace 2", "Trace 3", "Trace 4"]);
    expect(calls.find((c) => c.url === "/api/v1/traces/")?.params).toEqual({ student: "me" });

    // Depuis l'accueil, on choisit la situation dans la fenêtre de dépôt.
    await user.click(screen.getByRole("button", { name: "Déposer une trace" }));
    const dialog = screen.getByRole("dialog", { name: "Déposer une trace" });
    const form = within(dialog).getByRole("form", { name: "Déposer une trace" });
    await user.click(within(form).getByRole("button", { name: "Déposer la trace" }));
    expect(within(form).getByRole("alert")).toHaveTextContent("Choisissez la situation de cette trace.");
    expect(await within(form).findByRole("option", { name: "SAÉ 3.01 — Station de mesure" })).toBeInTheDocument();

    await user.click(within(form).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("test_accueil_equipe", async () => {
    mockApi(lead);
    renderAt("/");
    expect(await screen.findByRole("heading", { level: 1, name: "Bonjour Claire" })).toBeInTheDocument();
    const spaces = screen.getByRole("navigation", { name: "Mes espaces" });
    expect(within(spaces).getAllByRole("link").map((a) => a.textContent)).toEqual(["Situations", "Étudiants", "Mes groupes", "Référentiel"]);
    expect(screen.queryByRole("button", { name: "Déposer une trace" })).not.toBeInTheDocument();
    expect(await screen.findByText("État de l'API : disponible")).toBeInTheDocument();
  });
});
