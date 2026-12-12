import { describe, expect, it } from "vitest";

import type { FilmChange, FilmFrame, FilmOutcome, FilmRating } from "./api/generated/model";
import { byCompetence, criterionTracks, filmRatingText, levelAt, move } from "./film";

const change = (previous: FilmChange["previous"], level: FilmChange["level"], counted = true): FilmChange => ({
  outcome: "AC11.01",
  previous,
  level,
  counted,
  regression: false,
  regression_decision: "",
  comment: "",
  observations: [],
});

const rating = (key: string, label: string, extra: Partial<FilmRating> = {}): FilmRating => ({
  key,
  label,
  mode: "levels",
  block: "",
  scale: null,
  level: "",
  observed: null,
  value: null,
  ...extra,
});

const frame = (criteria: FilmRating[], state: FilmFrame["state"] = []): FilmFrame => ({
  assessment: crypto.randomUUID(),
  date: "2026-10-01T10:00:00+02:00",
  situation: null,
  assessors: [],
  grid_version: null,
  grid_changed: false,
  changes: [],
  criteria,
  state,
  comment: "",
});

describe("film de la progression", () => {
  it("test_mouvement_d_un_ac", () => {
    expect(move(change("", "in_progress"))).toBe("first");
    expect(move(change("in_progress", "acquired"))).toBe("up");
    expect(move(change("acquired", "in_progress"))).toBe("down");
    expect(move(change("acquired", "acquired"))).toBe("same");
    expect(move(change("acquired", "nacq", false))).toBe("overruled");
  });

  it("test_note_en_clair", () => {
    expect(filmRatingText(rating("r", "R", { level: "acquired" }))).toBe("Acquis");
    expect(filmRatingText(rating("d", "D", { observed: false }))).toBe("Non observé");
    expect(filmRatingText(rating("o", "O", { value: 14, scale: { min: 0, max: 20, min_label: "a", max_label: "b" } }))).toBe("14 / 20");
    expect(filmRatingText(rating("o", "O", { value: 4 }))).toBe("4 / 10");
    expect(filmRatingText(rating("x", "X"))).toBe("Non évalué");
  });

  it("test_suivi_des_criteres_par_cle", () => {
    const frames = [
      frame([rating("result", "Résultat", { level: "in_progress" }), rating("demo", "Démo", { observed: true })]),
      frame([rating("result", "Résultat livré", { level: "acquired" })], [{ outcome: "AC11.01", level: "acquired" }]),
    ];
    const tracks = criterionTracks(frames);
    expect(tracks.map((t) => [t.key, t.label, t.ratings.map((r) => r && filmRatingText(r))])).toEqual([
      ["result", "Résultat livré", ["En cours d'acquisition", "Acquis"]],
      ["demo", "Démo", ["Observé", null]],
    ]);
    expect(levelAt(frames[1], "AC11.01")).toBe("acquired");
    expect(levelAt(frames[0], "AC11.01")).toBeUndefined();
    expect(levelAt(undefined, "AC11.01")).toBeUndefined();
  });

  it("test_ac_par_competence", () => {
    const o = (code: string, n: number, name: string): FilmOutcome => ({
      uuid: code,
      code,
      text: code,
      competence: name,
      competence_number: n,
      competence_level: 1,
    });
    expect(byCompetence([o("AC11.01", 1, "Concevoir"), o("AC11.02", 1, "Concevoir"), o("AC12.01", 2, "Vérifier")]).map((g) => [g.competence, g.outcomes.length])).toEqual([
      ["C1 Concevoir", 2],
      ["C2 Vérifier", 1],
    ]);
  });
});
