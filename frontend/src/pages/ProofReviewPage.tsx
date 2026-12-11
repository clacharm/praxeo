import { useId, useState } from "react";
import { Link } from "react-router";

import { ProofStateBadge } from "../components/pae/ProofStateBadge";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1MeGroupsList, useV1ProofsList } from "../lib/api/generated/endpoints/v1/v1";
import type { ProofStateEnum } from "../lib/api/generated/model";
import { formatDate } from "../lib/traces";

const STATES: { value: ProofStateEnum | ""; label: string }[] = [
  { value: "submitted", label: "À examiner" },
  { value: "rework", label: "À retravailler" },
  { value: "validated", label: "Validées" },
  { value: "", label: "Tous les états" },
];

/**
 * Preuves à examiner : tous les responsables voient les preuves soumises de leur département.
 * Par défaut, celles des étudiants de leurs groupes (« Mes groupes ») qui attendent un examen.
 */
export default function ProofReviewPage() {
  usePageTitle("Preuves à examiner");
  const id = useId();
  const [state, setState] = useState<ProofStateEnum | "">("submitted");
  const [followed, setFollowed] = useState(true);
  const [mine, setMine] = useState(false);
  const [page, setPage] = useState(1);
  const groups = useV1MeGroupsList();
  const proofs = useV1ProofsList({
    ...(state ? { state } : {}),
    ...(followed ? { followed: true } : {}),
    ...(mine ? { reviewable: true } : {}),
    page,
  });
  const noGroups = followed && groups.data !== undefined && groups.data.length === 0;
  const change = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setPage(1);
  };

  return (
    <article aria-labelledby={`${id}-titre`} className="space-y-5">
      <h1 id={`${id}-titre`} className="text-2xl font-bold">
        Preuves à examiner
      </h1>
      <p className="text-slate-700">
        Les preuves soumises par les étudiants de votre département. Vous validez celles dont une trace vient d'une SAÉ où vous enseignez.
      </p>

      <form className="flex flex-wrap items-end gap-x-6 gap-y-3 rounded-md border border-trait bg-white p-3" onSubmit={(e) => e.preventDefault()}>
        <label className="flex flex-col text-sm">
          <span className="font-semibold">État</span>
          <select className="rounded border border-slate-300 px-2 py-1" value={state} onChange={(e) => change(setState)(e.target.value as ProofStateEnum | "")}>
            {STATES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="accent-vernis" checked={followed} onChange={(e) => change(setFollowed)(e.target.checked)} />
          Seulement les étudiants de mes groupes
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="accent-vernis" checked={mine} onChange={(e) => change(setMine)(e.target.checked)} />
          Seulement celles que je peux valider
        </label>
      </form>

      {noGroups && (
        <p className="rounded border border-amber-200 bg-amber-50 p-3 text-sm">
          Vous ne suivez encore aucun groupe : cochez vos groupes de TD ou de TP dans{" "}
          <Link to="/mes-groupes" className="underline">
            Mes groupes
          </Link>
          , ou décochez « Seulement les étudiants de mes groupes ».
        </p>
      )}

      {proofs.isError && <p role="alert">Impossible de charger les preuves.</p>}
      {!proofs.data ? (
        !proofs.isError && <p role="status">Chargement des preuves…</p>
      ) : proofs.data.results.length === 0 ? (
        <p className="text-slate-600">Aucune preuve ne correspond à ces filtres.</p>
      ) : (
        <>
          <p className="text-sm text-slate-600" role="status">
            {proofs.data.count} preuve{proofs.data.count > 1 ? "s" : ""}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <caption className="sr-only">Preuves, de la plus récemment soumise ou examinée à la plus ancienne</caption>
              <thead>
                <tr className="border-b border-trait text-left">
                  <th scope="col" className="px-2 py-1.5">Étudiant</th>
                  <th scope="col" className="px-2 py-1.5">Preuve</th>
                  <th scope="col" className="px-2 py-1.5">Compétence</th>
                  <th scope="col" className="px-2 py-1.5">Issue de</th>
                  <th scope="col" className="px-2 py-1.5">Depuis le</th>
                  <th scope="col" className="px-2 py-1.5">État</th>
                </tr>
              </thead>
              <tbody>
                {proofs.data.results.map((p) => (
                  <tr key={p.uuid} className="border-b border-trait align-baseline">
                    <td className="px-2 py-1.5">
                      <Link to={`/etudiants/${p.student.uuid}`} className="underline decoration-trait underline-offset-2">
                        {p.student.first_name} {p.student.last_name}
                      </Link>
                    </td>
                    <td className="px-2 py-1.5">
                      <Link to={`/preuves/${p.uuid}`} className="font-medium text-vernis underline underline-offset-2">
                        {p.title}
                      </Link>
                      {p.can_review && <span className="ml-2 text-xs text-vernis">à vous de l'examiner</span>}
                    </td>
                    <td className="px-2 py-1.5">{p.competence.short_name}</td>
                    <td className="px-2 py-1.5 text-slate-700">{p.situations.map((s) => s.title).join(", ")}</td>
                    <td className="px-2 py-1.5 tabular-nums">{p.state_changed_at ? formatDate(p.state_changed_at) : "—"}</td>
                    <td className="px-2 py-1.5">
                      <ProofStateBadge state={p.state} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(proofs.data.previous || proofs.data.next) && (
            <nav aria-label="Pages" className="flex gap-3 text-sm">
              <button type="button" className="rounded border border-trait px-2 py-1 disabled:opacity-40" disabled={!proofs.data.previous} onClick={() => setPage(page - 1)}>
                Page précédente
              </button>
              <button type="button" className="rounded border border-trait px-2 py-1 disabled:opacity-40" disabled={!proofs.data.next} onClick={() => setPage(page + 1)}>
                Page suivante
              </button>
            </nav>
          )}
        </>
      )}
    </article>
  );
}
