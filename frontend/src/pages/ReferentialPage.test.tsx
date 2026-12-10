import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Programme } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { renderAt } from "../test/render";

const programme: Programme = {
  uuid: "p1",
  code: "GEII",
  name: "Génie électrique et informatique industrielle",
  version: "PN 2027",
  status: "draft",
  notice: "Pré-version non validée par la CCN.",
  tracks: [
    { uuid: "t1", code: "ESE", name: "Électronique et systèmes embarqués" },
    { uuid: "t2", code: "EGE", name: "Électrotechnique et gestion de l'énergie" },
  ],
  competences: [
    {
      uuid: "c1",
      number: 1,
      track: null,
      short_name: "Concevoir",
      name: "Concevoir la partie GEII d'un système",
      components: [{ code: "CE1.01", text: "En adoptant une approche holistique", source: "pn2022" }],
      levels: [
        {
          uuid: "l1",
          number: 1,
          name: "Mener une conception partielle",
          source: "pn2022",
          outcomes: [{ uuid: "a1", code: "AC11.01", text: "Produire une analyse fonctionnelle", source: "pn2027" }],
        },
      ],
    },
    {
      uuid: "c4",
      number: 4,
      track: "ESE",
      short_name: "Implanter",
      name: "Implanter un système matériel ou logiciel",
      components: [],
      levels: [
        {
          uuid: "l2",
          number: 2,
          name: "",
          source: "missing",
          outcomes: [{ uuid: "a2", code: "AC24.01ESE", text: "Appliquer la procédure d'implantation", source: "pn2027" }],
        },
      ],
    },
    {
      uuid: "c5",
      number: 4,
      track: "EGE",
      short_name: "Installer",
      name: "Installer tout ou partie d'un système",
      components: [],
      levels: [],
    },
  ],
};

describe("page du référentiel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(http, "request").mockImplementation(async (config) => {
      if (config.url === "/api/v1/programmes/") {
        return { data: { count: 1, next: null, previous: null, results: [programme] } };
      }
      return { data: programme };
    });
  });

  it("test_affiche_competences_et_avertissement", async () => {
    renderAt("/referentiel");
    expect(await screen.findByRole("heading", { level: 1, name: "Référentiel GEII · PN 2027" })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent("non validée");
    expect(screen.getByRole("heading", { level: 2, name: /Concevoir/ })).toBeInTheDocument();
    expect(screen.getByText("AC11.01")).toBeInTheDocument();
    expect(document.title).toBe("Référentiel · Praxeo");
  });

  it("test_badges_de_provenance", async () => {
    renderAt("/referentiel");
    const concevoir = (await screen.findByRole("heading", { level: 2, name: /Concevoir/ })).closest("article")!;
    expect(within(concevoir).getAllByText("à vérifier")).toHaveLength(2); // CE et intitulé de niveau du PN 2022
    const implanter = screen.getByRole("heading", { level: 2, name: /Implanter/ }).closest("article")!;
    expect(within(implanter).getAllByText("à compléter")).toHaveLength(2); // CE et intitulé de niveau absents
  });

  it("test_filtre_par_parcours", async () => {
    const user = userEvent.setup();
    renderAt("/referentiel");
    await screen.findByRole("heading", { level: 2, name: /Implanter/ });
    expect(screen.getAllByRole("article")).toHaveLength(3);
    await user.click(screen.getByRole("radio", { name: /^EGE/ }));
    const titles = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(titles).toEqual([expect.stringContaining("Concevoir"), expect.stringContaining("Installer")]);
  });

  it("test_aucun_referentiel", async () => {
    vi.spyOn(http, "request").mockResolvedValue({ data: { count: 0, next: null, previous: null, results: [] } });
    renderAt("/referentiel");
    expect(await screen.findByText("Aucun référentiel n'est encore chargé.")).toBeInTheDocument();
  });

  it("test_erreur_de_chargement", async () => {
    vi.spyOn(http, "request").mockRejectedValue(new Error("réseau"));
    renderAt("/referentiel");
    // Une nouvelle tentative a lieu après ~1 s avant que l'erreur soit affichée.
    expect(await screen.findByRole("alert", {}, { timeout: 4000 })).toHaveTextContent("Impossible de charger");
  });

  it("test_lien_dans_l_en_tete", async () => {
    renderAt("/");
    expect(await screen.findByRole("link", { name: "Référentiel" })).toHaveAttribute("href", "/referentiel");
  });
});
