import { describe, expect, it } from "vitest";

import { move, toggle } from "./pae";

describe("ordre des traces d'une preuve", () => {
  it("test_toggle_ajoute_a_la_fin_ou_retire", () => {
    expect(toggle(["a", "b"], "c")).toEqual(["a", "b", "c"]);
    expect(toggle(["a", "b", "c"], "b")).toEqual(["a", "c"]);
  });

  it("test_move_deplace_d_une_place", () => {
    expect(move(["a", "b", "c"], 2, -1)).toEqual(["a", "c", "b"]);
    expect(move(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
  });

  it("test_move_sans_effet_au_bord", () => {
    expect(move(["a", "b"], 0, -1)).toEqual(["a", "b"]);
    expect(move(["a", "b"], 1, 1)).toEqual(["a", "b"]);
    expect(move(["a", "b"], 5, -1)).toEqual(["a", "b"]);
  });
});
