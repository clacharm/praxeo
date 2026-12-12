import { describe, expect, it } from "vitest";

import type { GridContent, Role, Situation } from "./api/generated/model";
import { authorDepartments, canDeriveFor, diffVersions, newKey } from "./grids";

const base: GridContent = {
  criteria: [
    { key: "result", label: "Résultat", mode: "levels", block: "transversal", descriptors: { acquired: "Conforme" }, expected: { level_1: "Fourni" } },
    { key: "approach", label: "Démarche", mode: "levels" },
  ],
  dimensions: [{ key: "production", label: "Production", question: "Ce qui est fait" }],
  observables: [{ outcome: "AC21.01", criteria: [{ key: "capteur", label: "Capteur étalonné", mode: "binary" }] }],
};

describe("grilles", () => {
  it("test_nouvelle_cle", () => {
    expect(newKey("Mesure de température", [])).toBe("mesure-de-temperature");
    expect(newKey("Résultat", ["resultat", "resultat-2"])).toBe("resultat-3");
    expect(newKey("!!!", [])).toBe("critere");
  });

  it("test_aucun_changement", () => {
    expect(diffVersions(base, structuredClone(base))).toEqual([]);
    expect(diffVersions({}, {})).toEqual([]);
  });

  it("test_ce_qui_change", () => {
    const next = structuredClone(base);
    const [result, approach] = next.criteria!;
    next.criteria = [
      { ...approach!, label: "Méthode", question: "Comment ?", block: "specific" },
      { ...result!, mode: "scale", scale: { min: 0, max: 20, min_label: "Faux", max_label: "Juste" }, descriptors: {}, expected: { level_1: "Seul" } },
      { key: "oral", label: "Oral" },
    ];
    next.dimensions = [];
    next.observables = [
      { outcome: "AC21.01", criteria: [{ key: "capteur", label: "Capteur étalonné", mode: "scale", scale: { min: 0, max: 5, min_label: "a", max_label: "b" } }, { key: "doc", label: "Documenté" }] },
      { outcome: "AC22.01", criteria: [{ key: "x", label: "Câblage" }] },
    ];
    expect(diffVersions(base, next)).toEqual([
      {
        kind: "changed",
        subject: "Critère Démarche",
        details: ["renommé « Méthode » (était « Démarche »)", "question", "devient propre à la SAÉ"],
      },
      {
        kind: "changed",
        subject: "Critère Résultat",
        details: ["notation : Curseur (était les 4 niveaux)", "descripteur « Acquis »", "attendu niveau 1"],
      },
      { kind: "added", subject: "Critère Oral", details: [] },
      { kind: "changed", subject: "Ordre des critères", details: [] },
      { kind: "removed", subject: "Dimension Production", details: [] },
      {
        kind: "changed",
        subject: "AC21.01",
        details: ["observable « Capteur étalonné » : notation : Curseur (était observé ou non)", "observable « Documenté » ajouté"],
      },
      { kind: "added", subject: "AC22.01", details: ["observable « Câblage »"] },
    ]);
  });

  it("test_changements_fins", () => {
    const next = structuredClone(base);
    next.dimensions = [{ key: "production", label: "Produit", question: "Autre", descriptors: { nacq: "Rien" } }];
    next.observables = [{ outcome: "AC21.01", criteria: [] }];
    const scaled: GridContent = { criteria: [{ key: "o", label: "Oral", mode: "scale", scale: { min: 0, max: 10, min_label: "a", max_label: "b" } }] };
    const rescaled: GridContent = { criteria: [{ key: "o", label: "Oral", mode: "scale", scale: { max: 20, min_label: "a", max_label: "c" } }] };
    expect(diffVersions(base, next).slice(-2)).toEqual([
      { kind: "changed", subject: "Dimension Production", details: ["renommée « Produit » (était « Production »)", "question", "descripteur « Non acquis »"] },
      { kind: "changed", subject: "AC21.01", details: ["observable « Capteur étalonné » retiré"] },
    ]);
    expect(diffVersions(scaled, rescaled)[0]?.details).toEqual(["curseur : 0 « a » à 20 « c »"]);
    expect(diffVersions({ ...base, observables: [] }, base).at(-1)?.kind).toBe("added");
    expect(diffVersions(base, { ...base, observables: [] }).at(-1)).toEqual({ kind: "removed", subject: "AC21.01", details: [] });
  });

  it("test_qui_derive", () => {
    const sae = { uuid: "s1", department: "GEII" } as Situation;
    const role = (r: Partial<Role>) => ({ role: "situation_teacher", department: "GEII", scope_type: "situation", scope_id: "s1", ...r }) as Role;
    expect(canDeriveFor([role({})], sae)).toBe(true);
    expect(canDeriveFor([role({ scope_id: "s2" })], sae)).toBe(false);
    expect(canDeriveFor([role({ role: "director", scope_type: "department", scope_id: null })], sae)).toBe(true);
    expect(canDeriveFor([role({ role: "director", department: "MMI" })], sae)).toBe(false);
    expect([...authorDepartments([role({}), role({ role: "jury_member", department: "MMI" })])]).toEqual(["GEII"]);
  });
});
