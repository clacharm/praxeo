import type { AssessmentLevelEnum, FilmChange, FilmFrame, FilmOutcome, FilmRating } from "./api/generated/model";
import { LEVEL_LABELS, LEVELS } from "./assessment";

/** Ce qu'une image fait à un AC : première évaluation, progrès, recul, maintien, ou régression annulée. */
export type Move = "first" | "up" | "down" | "same" | "overruled";

export function move(change: FilmChange): Move {
  if (!change.counted) return "overruled";
  if (!change.previous) return "first";
  const delta = LEVELS.indexOf(change.level) - LEVELS.indexOf(change.previous);
  return delta > 0 ? "up" : delta < 0 ? "down" : "same";
}

export const MOVE_LABELS: Record<Move, string> = {
  first: "première évaluation",
  up: "progrès",
  down: "recul",
  same: "niveau confirmé",
  overruled: "régression annulée : le niveau d'avant reste",
};

/** Une note du film en clair, courte : « Acquis », « Observé », « 14 / 20 », « Non évalué ». */
export function filmRatingText(r: Pick<FilmRating, "level" | "observed" | "value" | "scale">): string {
  if (r.level) return LEVEL_LABELS[r.level];
  if (r.observed === true) return "Observé";
  if (r.observed === false) return "Non observé";
  if (r.value === null) return "Non évalué";
  return `${r.value} / ${r.scale?.max ?? 10}`;
}

/** Niveau d'un AC après une image (absent : pas encore évalué). */
export function levelAt(frame: FilmFrame | undefined, code: string): AssessmentLevelEnum | undefined {
  return frame?.state.find((s) => s.outcome === code)?.level;
}

/** Les AC du film, par compétence, dans l'ordre du référentiel. */
export function byCompetence(outcomes: readonly FilmOutcome[]): { competence: string; outcomes: FilmOutcome[] }[] {
  const groups: { competence: string; outcomes: FilmOutcome[] }[] = [];
  for (const o of outcomes) {
    const name = `C${o.competence_number} ${o.competence}`;
    const last = groups[groups.length - 1];
    if (last?.competence === name) last.outcomes.push(o);
    else groups.push({ competence: name, outcomes: [o] });
  }
  return groups;
}

/** Suivi d'un critère par sa clé, d'une image à l'autre : son dernier libellé et sa note à chaque image (null : absent). */
export type CriterionTrack = { key: string; label: string; ratings: (FilmRating | null)[] };

export function criterionTracks(frames: readonly FilmFrame[]): CriterionTrack[] {
  const tracks = new Map<string, CriterionTrack>();
  frames.forEach((frame, i) => {
    for (const c of frame.criteria) {
      const track = tracks.get(c.key) ?? { key: c.key, label: c.label, ratings: frames.map(() => null) };
      track.label = c.label;
      track.ratings[i] = c;
      tracks.set(c.key, track);
    }
  });
  return [...tracks.values()];
}
