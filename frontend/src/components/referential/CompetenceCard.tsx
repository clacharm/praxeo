import type { Competence } from "../../lib/api/generated/model";
import { SourceBadge } from "./SourceBadge";

export function CompetenceCard({ competence }: { competence: Competence }) {
  const headingId = `competence-${competence.uuid}`;
  return (
    <article aria-labelledby={headingId} className="rounded-lg border border-slate-200 p-4 shadow-sm">
      <h2 id={headingId} className="text-lg font-bold text-praxeo-700">
        {competence.number}. {competence.short_name}
        {competence.track && (
          <span className="ml-2 rounded bg-praxeo-50 px-1.5 py-0.5 text-xs font-medium">parcours {competence.track}</span>
        )}
      </h2>
      <p className="text-slate-700">{competence.name}</p>

      <h3 className="mt-3 font-semibold">Composantes essentielles</h3>
      {competence.components.length === 0 ? (
        <p className="text-sm text-slate-600">
          Non disponibles dans les sources
          <SourceBadge source="missing" />
        </p>
      ) : (
        <ul className="list-disc pl-5 text-sm">
          {competence.components.map((ce) => (
            <li key={ce.code}>
              <span className="font-mono">{ce.code}</span> {ce.text}
              <SourceBadge source={ce.source} />
            </li>
          ))}
        </ul>
      )}

      {competence.levels.map((level) => (
        <section key={level.uuid} className="mt-3">
          <h3 className="font-semibold">
            Niveau {level.number}
            {level.name ? ` : ${level.name}` : ""}
            <SourceBadge source={level.source} />
          </h3>
          <ul className="list-disc pl-5 text-sm">
            {level.outcomes.map((ac) => (
              <li key={ac.uuid}>
                <span className="font-mono">{ac.code}</span> {ac.text}
                <SourceBadge source={ac.source} />
              </li>
            ))}
          </ul>
        </section>
      ))}
    </article>
  );
}
