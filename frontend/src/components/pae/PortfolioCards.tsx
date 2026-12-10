import { Link } from "react-router";

import type { Portfolio } from "../../lib/api/generated/model";

/** Une carte par PAÉ : compétence, niveau, preuves et AC prouvés. */
export function PortfolioCards({ portfolios, empty }: { portfolios: readonly Portfolio[]; empty: string }) {
  if (portfolios.length === 0) return <p className="text-slate-600">{empty}</p>;
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {portfolios.map((p) => (
        <li key={p.uuid} className="rounded border border-slate-200 p-4">
          <Link to={`/pae/${p.uuid}`} className="text-lg font-semibold text-praxeo-700 underline">
            {p.competence.short_name}
          </Link>
          <p className="text-sm text-slate-700">{p.competence.name}</p>
          <p className="mt-2 text-sm">
            Niveau {p.level} · {p.proof_count} preuve{p.proof_count > 1 ? "s" : ""} ({p.complete_count} complète
            {p.complete_count > 1 ? "s" : ""}) · AC prouvés : {p.proven_outcome_count} / {p.outcome_count}
          </p>
        </li>
      ))}
    </ul>
  );
}
