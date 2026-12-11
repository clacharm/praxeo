import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Connector, Me, SyncReport, SyncRun } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const director: Me = {
  uuid: "u1",
  username: "dir",
  first_name: "Dana",
  last_name: "Directrice",
  email: "dir@example.org",
  is_student: false,
  dev_login: false,
  tracks: [],
  roles: [{ role: "director", department: "GEII", scope_type: "", scope_id: null }],
  departments: [{ uuid: "d1", code: "GEII", name: "GEII" }],
};

const report: SyncReport = {
  dry_run: false,
  applied: true,
  rows: 6,
  students_created: 5,
  students_updated: 0,
  enrollments_created: 5,
  enrollments_updated: 0,
  enrollments_unchanged: 0,
  enrollments_archived: 1,
  semesters_created: 2,
  groups_created: 4,
  rejected: [],
  formsemestres: [{ title: "BUT GEII ESE", semester: 3, year: "2026-2027", students: 1, track: "ESE" }],
  skipped: [{ student: "Sansnip Camille", reasons: ["NIP invalide (4 à 20 chiffres)"] }],
  warnings: ["« Passerelle » ignoré."],
};

function run(overrides: Partial<SyncRun> = {}): SyncRun {
  return {
    uuid: "r1",
    connector: "c1",
    triggered_by: "Dana Directrice",
    dry_run: false,
    status: "success",
    started_at: "2026-12-11T06:00:00Z",
    ended_at: "2026-12-11T06:01:00Z",
    report,
    ...overrides,
  };
}

function connector(overrides: Partial<Connector> = {}): Connector {
  return {
    uuid: "c1",
    department: "GEII",
    kind: "scodoc",
    base_url: "https://scodoc.example.org/ScoDoc",
    remote_department: "GEII",
    enabled: true,
    credentials_present: true,
    last_run: run(),
    can_sync: true,
    ...overrides,
  };
}

function mockApi(connectors: Connector[], onSync?: (config: RequestConfig) => unknown) {
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    if (config.url === "/api/v1/connectors/c1/sync/" && onSync) return { data: await onSync(config) };
    switch (config.url) {
      case "/api/v1/me":
        return { data: director };
      case "/api/v1/connectors/":
        return { data: connectors };
      case "/api/v1/semesters/":
      case "/api/v1/regressions/":
        return { data: { count: 0, next: null, previous: null, results: [] } };
    }
    throw httpError(404, { detail: "Introuvable." });
  });
}

describe("synchronisation ScoDoc", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_rapport_de_la_derniere_synchronisation", async () => {
    mockApi([connector()]);
    renderAt("/etudiants");
    const section = await screen.findByRole("region", { name: "Synchroniser avec ScoDoc (GEII)" });
    const status = within(section).getByRole("status");
    expect(status).toHaveTextContent("(Dana Directrice) : terminée.");
    expect(status).toHaveTextContent("BUT GEII ESE : S3 2026-2027, parcours ESE, 1 inscrit(s)");
    expect(status).toHaveTextContent("5 nouvelle(s), 0 modifiée(s), 0 inchangée(s), 1 archivée(s)");
    expect(status).toHaveTextContent("1 étudiant(s) écarté(s)");
    expect(status).toHaveTextContent("Sansnip Camille : NIP invalide (4 à 20 chiffres)");
    expect(status).toHaveTextContent("« Passerelle » ignoré.");
  });

  it("test_lancer_une_simulation", async () => {
    const user = userEvent.setup();
    const bodies: unknown[] = [];
    mockApi([connector({ last_run: null })], (config) => {
      bodies.push(config.data);
      return run({ status: "running", report: null, dry_run: true });
    });
    renderAt("/etudiants");
    const section = await screen.findByRole("region", { name: "Synchroniser avec ScoDoc (GEII)" });
    expect(within(section).getByText("Aucune synchronisation pour l'instant.")).toBeInTheDocument();
    await user.click(within(section).getByRole("button", { name: "Simuler" }));
    await vi.waitFor(() => expect(bodies).toEqual([{ dry_run: true }]));
  });

  it("test_en_cours_echec_et_refus", async () => {
    const user = userEvent.setup();
    mockApi(
      [connector({ last_run: run({ status: "failed", report: { ...report, error: "ScoDoc injoignable." } }) })],
      () => {
        throw httpError(409, { detail: "Une synchronisation de ce connecteur est déjà en cours." });
      },
    );
    renderAt("/etudiants");
    const section = await screen.findByRole("region", { name: "Synchroniser avec ScoDoc (GEII)" });
    expect(within(section).getByText(/en échec : ScoDoc injoignable\./)).toBeInTheDocument();
    await user.click(within(section).getByRole("button", { name: "Synchroniser" }));
    expect(await within(section).findByText("Une synchronisation de ce connecteur est déjà en cours.")).toBeInTheDocument();
  });

  it("test_boutons_desactives", async () => {
    mockApi([
      connector({ last_run: run({ status: "running", report: null, dry_run: true }), credentials_present: false, enabled: false }),
    ]);
    renderAt("/etudiants");
    const section = await screen.findByRole("region", { name: "Synchroniser avec ScoDoc (GEII)" });
    expect(within(section).getByText(/Simulation en cours depuis le/)).toBeInTheDocument();
    expect(within(section).getByText(/Identifiants ScoDoc absents/)).toBeInTheDocument();
    expect(within(section).getByText("Connecteur désactivé.")).toBeInTheDocument();
    expect(within(section).getByRole("button", { name: "Simuler" })).toBeDisabled();
  });
});
