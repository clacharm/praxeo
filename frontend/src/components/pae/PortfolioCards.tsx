import { Link } from "react-router";

import type { Portfolio } from "../../lib/api/generated/model";

/** AC prouvés, un cran par AC ouvert. */
function ProvenBar({ proven, total }: { proven: number; total: number }) {
  return (
    <span aria-hidden="true" className="flex gap-0.5">
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={`h-1.5 flex-1 rounded-sm ${i < proven ? "bg-vernis" : "bg-trait"}`} />
      ))}
    </span>
  );
}

/** Une carte par PAÉ : compétence, niveau, preuves et AC prouvés. */
export function PortfolioCards({ portfolios, empty }: { portfolios: readonly Portfolio[]; empty: string }) {
  if (portfolios.length === 0) return <p className="text-slate-600">{empty}</p>;
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {portfolios.map((p) => (
        <li key={p.uuid} className="space-y-2 rounded-md border border-trait bg-white p-4">
          <Link to={`/pae/${p.uuid}`} className="font-display text-xl font-semibold text-vernis underline decoration-trait underline-offset-4 hover:decoration-vernis">
            {p.competence.short_name}
          </Link>
          <p className="text-sm text-slate-700">{p.competence.name}</p>
          <ProvenBar proven={p.proven_outcome_count} total={p.outcome_count} />
          <p className="text-sm">
            Niveau {p.level} · {p.proof_count} preuve{p.proof_count > 1 ? "s" : ""} ({p.complete_count} complète
            {p.complete_count > 1 ? "s" : ""}) · AC prouvés : {p.proven_outcome_count} / {p.outcome_count}
          </p>
        </li>
      ))}
    </ul>
  );
}
