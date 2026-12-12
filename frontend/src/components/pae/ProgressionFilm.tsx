import { useEffect, useState } from "react";

import type { Film, FilmChange, FilmFrame } from "../../lib/api/generated/model";
import { regressionStatus } from "../../lib/assessment";
import { byCompetence, criterionTracks, filmRatingText, levelAt, move, MOVE_LABELS, type Move } from "../../lib/film";
import { formatDate } from "../../lib/traces";
import { LevelGauge } from "../ui/LevelGauge";

const PLAY_EVERY_MS = 2500;

const MOVE_STYLE: Record<Move, string> = {
  first: "text-encre",
  up: "text-niveau-acquis",
  down: "text-niveau-nacq",
  same: "text-slate-600",
  overruled: "text-slate-600",
};

/**
 * Film de la progression : une image par évaluation publiée. On avance image par image, ou en lecture continue ;
 * à droite, l'état de chaque AC à la date de l'image ; dessous, chaque critère de grille suivi par sa clé.
 */
export function ProgressionFilm({ film }: { film: Film }) {
  const { frames, outcomes } = film;
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const last = frames.length - 1;
  const running = playing && index < last; // la lecture s'arrête d'elle-même à la dernière image

  useEffect(() => {
    if (!running) return;
    const timer = window.setTimeout(() => setIndex((i) => Math.min(i + 1, last)), PLAY_EVERY_MS);
    return () => window.clearTimeout(timer);
  }, [running, index, last]);

  if (frames.length === 0) {
    return <p className="text-slate-700">Aucune évaluation publiée pour l'instant : le film commencera avec la première.</p>;
  }

  const frame = frames[Math.min(index, last)] as FilmFrame;
  const changed = new Set(frame.changes.map((c) => c.outcome));
  const tracks = criterionTracks(frames);
  const go = (i: number) => {
    setPlaying(false);
    setIndex(Math.max(0, Math.min(i, last)));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3 rounded border border-trait bg-white p-3">
        <button type="button" onClick={() => go(index - 1)} disabled={index === 0} className="rounded border border-trait px-3 py-1 disabled:opacity-40">
          ← Précédente
        </button>
        <button type="button" onClick={() => go(index + 1)} disabled={index === last} className="rounded border border-trait px-3 py-1 disabled:opacity-40">
          Suivante →
        </button>
        <button
          type="button"
          onClick={() => {
            if (running) setPlaying(false);
            else {
              if (index === last) setIndex(0);
              setPlaying(true);
            }
          }}
          disabled={last === 0}
          className="rounded bg-vernis px-3 py-1 font-semibold text-white disabled:opacity-40 motion-reduce:hidden"
        >
          {running ? "Pause" : index === last ? "Rejouer depuis le début" : "Lire"}
        </button>
        <label className="flex min-w-48 flex-1 items-center gap-2 text-sm">
          <span className="sr-only">Image du film</span>
          <input
            type="range"
            min={1}
            max={frames.length}
            value={index + 1}
            onChange={(e) => go(Number(e.target.value) - 1)}
            aria-valuetext={`Évaluation ${index + 1} sur ${frames.length}, ${formatDate(frame.date)}`}
            className="flex-1 accent-vernis"
          />
        </label>
        <span aria-live="polite" className="text-sm font-semibold tabular-nums">
          {index + 1} / {frames.length}
        </span>
      </div>

      <ol aria-label="Évaluations du film" className="flex flex-wrap gap-1">
        {frames.map((f, i) => (
          <li key={f.assessment}>
            <button
              type="button"
              onClick={() => go(i)}
              aria-current={i === index ? "step" : undefined}
              title={`${formatDate(f.date)} · ${f.situation?.title ?? "hors situation"}`}
              className={`rounded px-2 py-0.5 text-xs tabular-nums ${i === index ? "bg-encre text-white" : "bg-vernis-soft text-encre"} ${f.grid_changed ? "ring-2 ring-niveau-encours" : ""}`}
            >
              {formatDate(f.date)}
            </button>
          </li>
        ))}
      </ol>

      <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <FrameDetail frame={frame} />
        <section aria-labelledby="titre-etat" className="space-y-3">
          <h3 id="titre-etat" className="font-semibold">
            Où en sont les AC le {formatDate(frame.date)}
          </h3>
          {byCompetence(outcomes).map((group) => (
            <div key={group.competence} className="space-y-1">
              <p className="text-sm font-semibold text-slate-700">{group.competence}</p>
              <ul className="space-y-1">
                {group.outcomes.map((o) => {
                  const level = levelAt(frame, o.code);
                  return (
                    <li
                      key={o.uuid}
                      className={`flex items-center justify-between gap-2 rounded px-2 py-1 ${changed.has(o.code) ? "bg-vernis-soft" : ""}`}
                      title={o.text}
                    >
                      <span className="text-sm font-semibold">
                        {o.code}
                        {changed.has(o.code) && <span className="sr-only"> (évalué dans cette image)</span>}
                      </span>
                      {level ? <LevelGauge level={level} /> : <span className="text-sm text-slate-500">pas encore évalué</span>}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </section>
      </div>

      {tracks.length > 0 && (
        <section aria-labelledby="titre-criteres-film" className="space-y-2">
          <h3 id="titre-criteres-film" className="font-semibold">
            Critères de grille, d'une évaluation à l'autre
          </h3>
          <div className="overflow-x-auto">
            <table className="text-sm">
              <thead>
                <tr>
                  <th scope="col" className="pr-4 text-left">
                    Critère
                  </th>
                  {frames.map((f, i) => (
                    <th key={f.assessment} scope="col" className={`px-2 text-left font-normal tabular-nums ${i === index ? "bg-vernis-soft font-semibold" : ""}`}>
                      {formatDate(f.date)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {tracks.map((t) => (
                  <tr key={t.key} className="border-t border-trait">
                    <th scope="row" className="pr-4 text-left font-normal">
                      {t.label}
                    </th>
                    {t.ratings.map((r, i) => (
                      <td key={frames[i]?.assessment} className={`px-2 py-1 ${i === index ? "bg-vernis-soft" : ""} ${r ? "" : "text-slate-400"}`}>
                        {r ? filmRatingText(r) : "–"}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-slate-600">« – » : le critère n'était pas noté ou ne figurait pas dans la grille de cette évaluation.</p>
        </section>
      )}
    </div>
  );
}

function FrameDetail({ frame }: { frame: FilmFrame }) {
  const general = frame.criteria.filter((c) => c.block !== "specific");
  const specific = frame.criteria.filter((c) => c.block === "specific");
  return (
    <section aria-labelledby="titre-image" className="space-y-4 rounded border border-trait bg-white p-4">
      <header className="space-y-1">
        <h3 id="titre-image" className="text-lg font-semibold">
          {frame.situation?.title ?? "Évaluation hors situation"}, le {formatDate(frame.date)}
        </h3>
        {frame.assessors.length > 0 && (
          <p className="text-sm text-slate-700">Évaluée par {frame.assessors.map((a) => `${a.first_name} ${a.last_name}`).join(", ")}</p>
        )}
        {frame.grid_version && (
          <p className="text-sm text-slate-700">
            Grille « {frame.grid_version.title} », version {frame.grid_version.number}
            {frame.grid_changed && <strong className="ml-2 rounded bg-niveau-encours/15 px-1.5 text-niveau-encours">grille différente de l'évaluation précédente</strong>}
          </p>
        )}
      </header>

      <ul aria-label="AC évalués" className="space-y-3">
        {frame.changes.map((c) => (
          <ChangeLine key={c.outcome} change={c} />
        ))}
      </ul>

      {frame.criteria.length > 0 && (
        <div className="space-y-1">
          <h4 className="text-sm font-semibold">Critères de la grille</h4>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5 text-sm">
            {[...general, ...specific].map((c) => (
              <div key={c.key} className="contents">
                <dt className="text-slate-700">
                  {c.label}
                  {c.block === "specific" && <span className="text-xs text-slate-500"> (propre à la SAÉ)</span>}
                </dt>
                <dd>{filmRatingText(c)}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {frame.comment && <p className="border-l-2 border-trait pl-3 text-sm italic">{frame.comment}</p>}
    </section>
  );
}

function ChangeLine({ change }: { change: FilmChange }) {
  const m = move(change);
  const status = regressionStatus(change.regression_decision);
  return (
    <li className="space-y-1">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-semibold">{change.outcome}</span>
        {change.previous && (
          <>
            <LevelGauge level={change.previous} />
            <span aria-hidden="true">→</span>
          </>
        )}
        <span className={m === "overruled" ? "line-through opacity-60" : ""}>
          <LevelGauge level={change.level} />
        </span>
        <span className={`text-sm ${MOVE_STYLE[m]}`}>{MOVE_LABELS[m]}</span>
      </div>
      {change.regression && status && m !== "overruled" && <p className="text-sm text-niveau-nacq">{status}</p>}
      {change.observations.length > 0 && (
        <ul aria-label={`Observables de ${change.outcome}`} className="ml-4 list-disc text-sm text-slate-700">
          {change.observations.map((o) => (
            <li key={o.key}>
              {o.label} : {filmRatingText(o)}
            </li>
          ))}
        </ul>
      )}
      {change.comment && <p className="ml-4 text-sm text-slate-700">{change.comment}</p>}
    </li>
  );
}
