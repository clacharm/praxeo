import { Link, useParams } from "react-router";

import { AddProof } from "../components/pae/AddProof";
import { ProofList } from "../components/pae/ProofList";
import { usePageTitle } from "../hooks/usePageTitle";
import { useMe } from "../hooks/useMe";
import { useV1PortfoliosRetrieve, useV1ProofsList } from "../lib/api/generated/endpoints/v1/v1";
import { httpStatus } from "../lib/http";

/** Un PAÉ : AC ouverts et preuves ; l'étudiant y ajoute des preuves. */
export default function PortfolioPage() {
  const { uuid = "" } = useParams();
  const { me } = useMe();
  const portfolio = useV1PortfoliosRetrieve(uuid);
  const proofs = useV1ProofsList({ portfolio: uuid });
  const p = portfolio.data;
  usePageTitle(p ? `PAÉ ${p.competence.short_name}` : "PAÉ");

  if (portfolio.isError) {
    return (
      <p role="alert">
        {httpStatus(portfolio.error) === 404 ? "Ce PAÉ n'existe pas ou ne vous est pas accessible." : "Impossible de charger le PAÉ."}
      </p>
    );
  }
  if (!p) return <p role="status">Chargement du PAÉ…</p>;
  const own = p.student.uuid === me?.uuid;

  return (
    <article aria-labelledby="titre-portfolio" className="space-y-6">
      <p>
        <Link to={own ? "/pae" : `/etudiants/${p.student.uuid}`} className="text-sm underline">
          ← {own ? "Mon PAÉ" : `${p.student.first_name} ${p.student.last_name}`}
        </Link>
      </p>
      <h1 id="titre-portfolio" className="text-2xl font-bold">
        PAÉ {p.competence.short_name}
        {!own && ` — ${p.student.first_name} ${p.student.last_name}`}
      </h1>
      <p className="text-slate-700">
        {p.competence.name} · niveau {p.level}
      </p>

      <section aria-labelledby="titre-ac" className="space-y-2">
        <h2 id="titre-ac" className="text-lg font-semibold">
          Apprentissages critiques ({p.proven_outcome_count} / {p.outcome_count} prouvés)
        </h2>
        <ul className="space-y-1">
          {p.outcomes.map((o) => (
            <li key={o.uuid} className="flex gap-2">
              <span className="font-semibold">{o.code}</span>
              <span className="flex-1">{o.text}</span>
              <span className={o.proof_count > 0 ? "text-green-800" : "text-slate-500"}>
                {o.proof_count} preuve{o.proof_count > 1 ? "s" : ""}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="titre-preuves" className="space-y-3">
        <h2 id="titre-preuves" className="text-lg font-semibold">
          Preuves
        </h2>
        {p.can_edit && <AddProof portfolio={p.uuid} student={p.student.uuid} />}
        {proofs.isError && <p>Impossible de charger les preuves.</p>}
        {proofs.data && <ProofList proofs={proofs.data.results} empty="Aucune preuve pour l'instant." />}
      </section>
    </article>
  );
}
