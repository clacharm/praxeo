import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Enrollment, Me, Trace } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const director: Me = {
  uuid: "dir",
  username: "directeur",
  first_name: "Dominique",
  last_name: "Directeur",
  email: "",
  is_student: false,
  dev_login: false,
  tracks: [],
  roles: [{ role: "director", department: "GEII", scope_type: "", scope_id: null }],
  departments: [{ uuid: "d1", code: "GEII", name: "GEII" }],
};

const enrollment: Enrollment = {
  uuid: "e1",
  student: { uuid: "s1", last_name: "Martin", first_name: "Alice", email: "alice@example.org" },
  semester: "sem1",
  semester_label: "S1 · 2026-2027",
  track: null,
  groups: ["TD1", "TP1A"],
  status: "active",
};

const trace: Trace = {
  uuid: "t1",
  kind: "text",
  title: "Montage du hacheur",
  body: "J'ai câblé la carte.",
  url: "",
  captured_at: "2026-12-10T09:00:00Z",
  situation: { uuid: "x1", title: "SAÉ 1.01", kind: "sae" },
  owner: { uuid: "s1", first_name: "Alice", last_name: "Martin" },
  files: [],
  contextualization: { who: "", when: "", what: "", where: "" },
  context_status: "to_contextualize",
  created_at: "2026-12-10T09:00:00Z",
  updated_at: "2026-12-10T09:00:00Z",
  can_edit: false,
  outcomes: [],
  components: [],
  professional_situations: [],
  uses: [],
};

const sae = {
  uuid: "x1",
  kind: "sae",
  origin: "institutional",
  department: "GEII",
  semester: "sem1",
  semester_label: "S1 · 2026-2027",
  owner: null,
  title: "SAÉ 1.01",
  description: "",
  starts_on: null,
  ends_on: null,
  targeted_outcomes: [],
  outcomes: [],
  audience: null,
  can_edit: false,
};

const page = (results: unknown[]) => ({ data: { count: results.length, next: null, previous: null, results } });

function mockApi(me: Me, enrollments: Enrollment[]) {
  const calls: RequestConfig[] = [];
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    switch (config.url) {
      case "/api/v1/me":
        return { data: me };
      case "/api/v1/enrollments/":
        return page(enrollments);
      case "/api/v1/situations/":
        return page(config.params?.audience_of ? [sae] : []);
      case "/api/v1/traces/":
        return page([trace]);
      case "/api/v1/semesters/":
        return page([]);
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

describe("fiche étudiant", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_fiche_affiche_inscription_et_traces", async () => {
    const calls = mockApi(director, [enrollment]);
    renderAt("/etudiants/s1");
    expect(await screen.findByRole("heading", { level: 1, name: "Alice Martin" })).toBeInTheDocument();
    expect(screen.getByText("S1 · 2026-2027 · TD1, TP1A")).toBeInTheDocument();
    const traces = await screen.findByRole("region", { name: /Traces \(1, dont 1 à contextualiser\)/ });
    expect(within(traces).getByRole("link", { name: /Montage du hacheur/ })).toHaveAttribute("href", "/traces/t1");
    for (const url of ["/api/v1/enrollments/", "/api/v1/traces/", "/api/v1/situations/"]) {
      expect(calls.find((c) => c.url === url)?.params).toMatchObject({ student: "s1" });
    }
    // Ses SAÉ : vers son suivi dans la SAÉ, et vers son évaluation.
    const saes = screen.getByRole("region", { name: "SAÉ et situations suivies" });
    expect(within(saes).getByRole("link", { name: "SAÉ 1.01" })).toHaveAttribute("href", "/situations/x1?onglet=suivi&groupe=tous&nom=Martin");
    expect(within(saes).getByRole("link", { name: "Carnet dans SAÉ 1.01" })).toHaveAttribute("href", "/situations/x1/carnets/s1");
    expect(within(saes).getByRole("link", { name: "Évaluer dans SAÉ 1.01" })).toHaveAttribute("href", "/situations/x1/evaluations/s1");
    expect(within(saes).getByText("S1 · 2026-2027")).toBeInTheDocument();
    expect(calls.some((c) => c.params?.audience_of === "s1" && c.params?.origin === "institutional")).toBe(true);
  });

  it("test_fiche_inaccessible", async () => {
    mockApi(director, []);
    renderAt("/etudiants/inconnu");
    expect(await screen.findByRole("alert")).toHaveTextContent("n'existe pas ou ne vous est pas accessible");
  });

  it("test_lien_changer_de_compte_en_dev", async () => {
    mockApi({ ...director, dev_login: true }, [enrollment]);
    renderAt("/etudiants/s1");
    expect(await screen.findByRole("link", { name: "Changer de compte (dév.)" })).toHaveAttribute("href", "/auth/dev/");
  });
});
