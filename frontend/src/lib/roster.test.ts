import { describe, expect, it } from "vitest";

import type { RosterEntry } from "./api/generated/model";
import { groupFromParam, matches, MINE, NO_FILTER, rosterGroups } from "./roster";

function entry(first: string, last: string, groups: string[]): RosterEntry {
  return {
    student: { uuid: last, first_name: first, last_name: last },
    assessment: null,
    groups,
    trace_count: 0,
    contextualized_count: 0,
    proof_count: 0,
    positioned_count: 0,
    last_deposit: null,
  };
}

describe("filtre des étudiants", () => {
  const theo = entry("Théo", "Martin", ["TD3", "TP3B"]);
  it("test_groupes_dedoublonnes_et_tries", () => {
    expect(rosterGroups([theo, entry("A", "B", ["TP3A", "TD3"])])).toEqual(["TD3", "TP3A", "TP3B"]);
  });
  it("test_filtre_par_groupe_et_par_nom_sans_accents", () => {
    expect(matches(theo, NO_FILTER)).toBe(true);
    expect(matches(theo, { group: "TP3B", q: "" })).toBe(true);
    expect(matches(theo, { group: "TP3A", q: "" })).toBe(false);
    expect(matches(theo, { group: "", q: " theo " })).toBe(true);
    expect(matches(theo, { group: "", q: "mart" })).toBe(true);
    expect(matches(theo, { group: "", q: "nathan" })).toBe(false);
  });

  it("test_mes_groupes", () => {
    const nathan = entry("Nathan", "Lambert", ["TD3", "TP3A"]);
    expect(matches(nathan, { group: MINE, q: "" }, ["TP3A"])).toBe(true);
    expect(matches(theo, { group: MINE, q: "" }, ["TP3A"])).toBe(false);
    expect(matches(theo, { group: MINE, q: "" })).toBe(false);
    expect(groupFromParam(null, [nathan, theo], ["TP3A"])).toBe(MINE);
    expect(groupFromParam(null, [theo], ["TP3A"])).toBe("");
    expect(groupFromParam(null, [nathan], [])).toBe("");
    expect(groupFromParam("tous", [nathan], ["TP3A"])).toBe("");
    expect(groupFromParam("TD3", [nathan], ["TP3A"])).toBe("TD3");
  });
});
