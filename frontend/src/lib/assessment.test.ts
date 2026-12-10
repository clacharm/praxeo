import { describe, expect, it } from "vitest";

import { gap, ofName } from "./assessment";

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
});
