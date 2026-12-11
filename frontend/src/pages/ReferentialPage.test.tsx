import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Programme } from "../lib/api/generated/model";
import { http } from "../lib/http";
import { httpError, type RequestConfig } from "../test/http";
import { renderAt } from "../test/render";

const programme: Programme = {
  uuid: "p1",
  code: "GEII",
  name: "Génie électrique et informatique industrielle",
  version: "PN 2027",
  status: "draft",
  notice: "Pré-version non validée par la CCN.",
  can_edit: false,
  tracks: [
    { uuid: "t1", code: "ESE", name: "Électronique et systèmes embarqués", source: "pn2027" },
    { uuid: "t2", code: "EGE", name: "Électrotechnique et gestion de l'énergie", source: "pn2027" },
  ],
  competences: [
    {
      uuid: "c1",
      number: 1,
      track: null,
      short_name: "Concevoir",
      name: "Concevoir la partie GEII d'un système",
      source: "pn2027",
      components: [{ id: 1, code: "CE1.01", text: "En adoptant une approche holistique", source: "pn2022" }],
      professional_situations: [],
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
      source: "pn2027",
      components: [],
      professional_situations: [],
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
      source: "pn2027",
      components: [],
      professional_situations: [],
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

  it("test_lecture_seule_sans_droit", async () => {
    renderAt("/referentiel");
    await screen.findByRole("heading", { level: 2, name: /Concevoir/ });
    expect(screen.queryByRole("region", { name: "Administration du référentiel" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Modifier/ })).not.toBeInTheDocument();
    expect(screen.queryByText("Situations professionnelles")).not.toBeInTheDocument(); // aucune à montrer
  });
});

describe("administration du référentiel", () => {
  const local: Programme = {
    ...programme,
    can_edit: true,
    tracks: [...programme.tracks, { uuid: "t9", code: "MEC", name: "Mécatronique", source: "local" }],
    competences: [
      {
        ...programme.competences[0]!,
        professional_situations: [{ uuid: "sp1", code: "SP1.1", text: "Étude", source: "local" }],
      },
    ],
  };
  let calls: RequestConfig[];

  function mockApi(onWrite: (config: RequestConfig) => unknown = (config) => config.data) {
    calls = [];
    vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
      if (config.method && config.method !== "GET") {
        calls.push(config);
        return { data: await onWrite(config) };
      }
      if (config.url === "/api/v1/programmes/") {
        return { data: { count: 1, next: null, previous: null, results: [local] } };
      }
      return { data: local };
    });
  }

  beforeEach(() => vi.restoreAllMocks());

  it("test_ajouter_un_ac_et_une_competence", async () => {
    const user = userEvent.setup();
    mockApi();
    renderAt("/referentiel");
    const tools = await screen.findByRole("region", { name: "Administration du référentiel" });
    expect(within(tools).getByText("ajout local")).toBeInTheDocument(); // parcours MEC

    await user.click(screen.getByRole("button", { name: "Ajouter un AC au niveau 1" }));
    expect(screen.getByLabelText("Code")).toHaveFocus();
    await user.type(screen.getByLabelText("Code"), "AC11.04");
    await user.type(screen.getByLabelText("Texte"), "Documenter");
    await user.click(screen.getByRole("button", { name: "Ajouter" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toMatchObject({
      url: "/api/v1/referential/outcomes/",
      method: "POST",
      data: { level: "l1", code: "AC11.04", text: "Documenter" },
    });
    await vi.waitFor(() => expect(screen.queryByLabelText("Code")).not.toBeInTheDocument());

    await user.click(within(tools).getByRole("button", { name: "Ajouter une compétence" }));
    await user.type(screen.getByLabelText("Numéro"), "4");
    await user.selectOptions(screen.getByLabelText("Parcours"), "t9");
    await user.type(screen.getByLabelText("Nom court"), "Animer");
    await user.type(screen.getByLabelText("Intitulé"), "Animer une ligne");
    await user.click(within(tools).getByRole("button", { name: "Ajouter" }));
    await vi.waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]).toMatchObject({
      url: "/api/v1/referential/competences/",
      data: { programme: "p1", number: 4, track: "t9", short_name: "Animer", name: "Animer une ligne" },
    });
  });

  it("test_corriger_un_element_national", async () => {
    const user = userEvent.setup();
    mockApi();
    renderAt("/referentiel");
    await user.click(await screen.findByRole("button", { name: "Modifier l'AC AC11.01" }));
    expect(screen.queryByLabelText("Code")).not.toBeInTheDocument(); // repère national : non modifiable
    expect(screen.queryByRole("button", { name: "Supprimer l'AC AC11.01" })).not.toBeInTheDocument();
    await user.clear(screen.getByLabelText("Texte"));
    await user.type(screen.getByLabelText("Texte"), "Analyse corrigée");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toMatchObject({ url: "/api/v1/referential/outcomes/a1/", method: "PATCH", data: { text: "Analyse corrigée" } });
  });

  it("test_supprimer_un_ajout_local_refuse", async () => {
    const user = userEvent.setup();
    mockApi(() => {
      throw httpError(409, { detail: "Suppression impossible : cet élément est relié à : situations." });
    });
    renderAt("/referentiel");
    await user.click(await screen.findByRole("button", { name: "Supprimer la situation professionnelle SP1.1" }));
    const confirm = screen.getByRole("group", { name: "Supprimer la situation professionnelle SP1.1 ?" });
    await user.click(within(confirm).getByRole("button", { name: "Annuler" }));
    expect(calls).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Supprimer la situation professionnelle SP1.1" }));
    await user.click(screen.getByRole("button", { name: "Confirmer la suppression" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("relié à : situations");
    expect(calls[0]).toMatchObject({ url: "/api/v1/referential/professional-situations/sp1/", method: "DELETE" });
  });

  it("test_erreur_de_saisie_puis_annulation", async () => {
    const user = userEvent.setup();
    mockApi(() => {
      throw httpError(400, { number: ["Ce niveau existe déjà pour cette compétence."] });
    });
    renderAt("/referentiel");
    await user.click(await screen.findByRole("button", { name: "Ajouter un niveau" }));
    await user.type(screen.getByLabelText("Niveau (année de BUT, 1 à 3)"), "1");
    await user.click(screen.getByRole("button", { name: "Ajouter" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ce niveau existe déjà");
    expect(calls[0]).toMatchObject({ data: { competence: "c1", number: 1, name: "" } });
    await user.click(screen.getByRole("button", { name: "Annuler" }));
    expect(screen.getByRole("button", { name: "Ajouter un niveau" })).toBeInTheDocument();
  });
});
