import { describe, expect, it } from "vitest";

import { gap, isRated, NO_RATING, ofName, ratingText } from "./assessment";

describe("assessment", () => {
  it("test_elision_devant_une_voyelle", () => {
    expect(ofName("Franck Barthelemy")).toBe("de Franck Barthelemy");
    expect(ofName("Andrée Arnaud")).toBe("d'Andrée Arnaud");
    expect(ofName("Édouard Richard")).toBe("d'Édouard Richard");
    expect(ofName("Hélène Mercier")).toBe("d'Hélène Mercier");
  });

  it("test_ecart_formule_pour_tous_les_lecteurs", () => {
    expect(gap("in_progress", "acquired")).toBe(
      "positionnement en dessous de l'évaluation",
    );
    expect(gap("acquired", "in_progress")).toBe(
      "positionnement au-dessus de l'évaluation",
    );
    expect(gap("acquired", "exceeded")).toBeNull();
  });

  it("test_texte_de_la_note", () => {
    const oral = { key: "oral", label: "Oral", mode: "scale" as const, scale: { min_label: "a", max_label: "b" } };
    expect(ratingText(oral, { value: 3 })).toBe("3 (de 0 « a » à 10 « b »)");
    expect(ratingText(undefined, { value: 3 })).toBe("3");
    expect(ratingText(undefined, { level: "exceeded" })).toBe("Dépassé");
    expect(ratingText(undefined, { observed: false })).toBe("Non observé");
    expect(ratingText(undefined, NO_RATING)).toBe("Non évalué");
    expect([isRated(NO_RATING), isRated({ ...NO_RATING, value: 0 })]).toEqual([false, true]);
  });
});
