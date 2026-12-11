import { useId, useState } from "react";
import { Link } from "react-router";

import { useV1ProofsList, useV1TracesList } from "../../lib/api/generated/endpoints/v1/v1";
import type { Proof, RosterEntry, Situation, Trace } from "../../lib/api/generated/model";
import { matches, MINE, rosterGroups, type StudentFilter } from "../../lib/roster";
import { formatDate } from "../../lib/traces";
import { INPUT } from "../../lib/ui";

/** Filtre commun aux onglets de l'équipe : limiter la vue à un groupe ou à quelques noms. */
export function StudentFilterBar({
  roster,
  mine,
  value,
  onChange,
}: {
  roster: readonly RosterEntry[];
  /** Groupes que l'enseignant suit, dans le semestre de la situation. */
  mine: readonly string[];
  value: StudentFilter;
  onChange: (f: StudentFilter) => void;
}) {
  const id = useId();
  const groups = rosterGroups(roster);
  const shown = roster.filter((r) => matches(r, value, mine)).length;
  return (
    <div role="search" aria-label="Filtrer les étudiants" className="flex flex-wrap items-end gap-4 rounded-md border border-trait bg-white p-3">
      {groups.length > 0 && (
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-groupe`} className="text-sm font-medium">
            Groupe
          </label>
          <select id={`${id}-groupe`} className={INPUT} value={value.group} onChange={(e) => onChange({ ...value, group: e.target.value })}>
            <option value="">Tous</option>
            {mine.length > 0 && <option value={MINE}>Mes groupes ({mine.join(", ")})</option>}
            {groups.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>
        </div>
      )}
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-nom`} className="text-sm font-medium">
          Nom ou prénom
        </label>
        <input id={`${id}-nom`} type="search" className={INPUT} value={value.q} onChange={(e) => onChange({ ...value, q: e.target.value })} />
      </div>
      <p role="status" className="pb-2 text-sm text-slate-600">
        {shown === roster.length ? `${roster.length} étudiant${roster.length > 1 ? "s" : ""}` : `${shown} sur ${roster.length} étudiants`}
      </p>
      <Link to="/mes-groupes" className="ml-auto pb-2 text-sm text-vernis underline underline-offset-2">
        {mine.length > 0 ? "Changer mes groupes" : "Choisir mes groupes"}
      </Link>
    </div>
  );
}

/** Vers l'évaluation dans la situation, et vers la fiche de l'étudiant (ses SAÉ, ses PAÉ). */
function StudentLinks({ situation, entry: r }: { situation: string; entry: RosterEntry }) {
  const who = `${r.student.first_name} ${r.student.last_name}`;
  return (
    <span className="flex gap-3">
      <Link to={`/situations/${situation}/evaluations/${r.student.uuid}`} className="text-vernis underline underline-offset-2" aria-label={`Évaluer ${who}`}>
        Évaluer
      </Link>
      <Link to={`/situations/${situation}/carnets/${r.student.uuid}`} className="text-vernis underline underline-offset-2" aria-label={`Carnet de ${who}`}>
        Carnet
      </Link>
      <Link to={`/etudiants/${r.student.uuid}`} className="text-vernis underline underline-offset-2" aria-label={`Fiche et PAÉ de ${who}`}>
        Fiche et PAÉ
      </Link>
    </span>
  );
}

function name(r: RosterEntry): string {
  return `${r.student.last_name} ${r.student.first_name}`;
}

/** Inscription : qui suit la situation, et d'où vient la liste (public de la SAÉ). */
export function EnrolledStudents({ situation, roster, onConfigure }: { situation: Situation; roster: readonly RosterEntry[]; onConfigure?: () => void }) {
  const audience = situation.audience;
  const restricted = audience && (audience.groups.length > 0 || audience.students.length > 0);
  return (
    <>
      <p className="text-slate-700">
        {situation.origin === "personal"
          ? "Situation personnelle : seul son auteur la suit."
          : restricted
            ? `Public choisi : ${[
                audience.groups.length > 0 ? `groupes ${audience.groups.map((g) => g.name).join(", ")}` : "",
                audience.students.length > 0 ? `${audience.students.length} étudiant${audience.students.length > 1 ? "s" : ""} ajouté${audience.students.length > 1 ? "s" : ""} un par un` : "",
              ]
                .filter(Boolean)
                .join(" et ")}.`
            : "Tous les inscrits du semestre suivent cette situation."}{" "}
        {onConfigure && (
          <button type="button" className="font-medium text-vernis underline underline-offset-2" onClick={onConfigure}>
            Modifier le public
          </button>
        )}
      </p>
      {roster.length === 0 ? (
        <p className="text-slate-600">Aucun étudiant ne correspond.</p>
      ) : (
        <ul className="grid gap-1 sm:grid-cols-2">
          {roster.map((r) => (
            <li key={r.student.uuid} className="flex justify-between gap-3 rounded-md border border-trait bg-white px-3 py-1.5">
              <Link to={`/etudiants/${r.student.uuid}`} className="text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis">
                {name(r)}
              </Link>
              <span className="text-sm text-slate-600">{r.groups.join(", ")}</span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Évaluation : chaque étudiant et l'état de son évaluation dans la situation. */
export function AssessmentList({ situation, roster }: { situation: string; roster: readonly RosterEntry[] }) {
  if (roster.length === 0) return <p className="text-slate-600">Aucun étudiant ne correspond.</p>;
  return (
    <ul className="grid gap-1 sm:grid-cols-2">
      {roster.map((r) => (
        <li key={r.student.uuid} className="flex justify-between gap-3 rounded-md border border-trait bg-white px-3 py-1.5">
          <Link
            to={`/situations/${situation}/evaluations/${r.student.uuid}`}
            className="text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis"
          >
            {name(r)}
          </Link>
          <span className="flex items-baseline gap-3 text-sm text-slate-600">
            {r.assessment === null ? "à évaluer" : r.assessment.published_at ? "publiée" : "brouillon"}
            <Link to={`/etudiants/${r.student.uuid}`} className="text-vernis underline underline-offset-2" aria-label={`Fiche et PAÉ de ${r.student.first_name} ${r.student.last_name}`}>
              Fiche et PAÉ
            </Link>
          </span>
        </li>
      ))}
    </ul>
  );
}

type Deposit = { kind: "proof"; at: string; item: Proof } | { kind: "trace"; at: string; item: Trace };

/** Derniers dépôts : les preuves, et les traces si on le demande, du plus récent au plus ancien. */
export function RecentDeposits({ situation, students }: { situation: string; students: ReadonlySet<string> }) {
  const [withTraces, setWithTraces] = useState(false);
  const proofs = useV1ProofsList({ situation });
  const traces = useV1TracesList({ situation }, { query: { enabled: withTraces } });
  const deposits: Deposit[] = [
    ...(proofs.data?.results ?? []).map((p): Deposit => ({ kind: "proof", at: p.created_at, item: p })),
    ...(withTraces ? (traces.data?.results ?? []) : []).map((t): Deposit => ({ kind: "trace", at: t.created_at, item: t })),
  ]
    .filter((d) => students.has(d.kind === "proof" ? d.item.trace.owner.uuid : d.item.owner.uuid))
    .sort((a, b) => b.at.localeCompare(a.at));

  return (
    <>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={withTraces} onChange={(e) => setWithTraces(e.target.checked)} />
        Afficher aussi les traces
      </label>
      {proofs.isError && <p role="alert">Impossible de charger les preuves.</p>}
      {!proofs.data ? (
        !proofs.isError && <p role="status">Chargement…</p>
      ) : deposits.length === 0 ? (
        <p className="text-slate-600">{withTraces ? "Aucun dépôt pour ces étudiants." : "Aucune preuve pour ces étudiants."}</p>
      ) : (
        <ul aria-label="Derniers dépôts" className="divide-y divide-trait rounded-md border border-trait bg-white">
          {deposits.map((d) => {
            const owner = d.kind === "proof" ? d.item.trace.owner : d.item.owner;
            return (
              <li key={`${d.kind}-${d.item.uuid}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-3 py-2">
                <span className={`rounded px-1.5 py-0.5 text-xs font-semibold ${d.kind === "proof" ? "bg-vernis-soft text-vernis" : "bg-papier text-slate-700"}`}>
                  {d.kind === "proof" ? "Preuve" : "Trace"}
                </span>
                <Link
                  to={d.kind === "proof" ? `/preuves/${d.item.uuid}` : `/traces/${d.item.uuid}`}
                  className="font-medium text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis"
                >
                  {d.kind === "proof" ? d.item.trace.title : d.item.title}
                </Link>
                <span className="text-sm text-slate-700">
                  {owner.first_name} {owner.last_name}
                  {d.kind === "proof" && `, ${d.item.competence.short_name}`}
                </span>
                <span className="ml-auto text-sm text-slate-600">{formatDate(d.at)}</span>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}

/** Suivi de remplissage : ce que chaque étudiant a déposé dans la situation. */
export function FillTracking({ situation, roster, outcomeCount }: { situation: string; roster: readonly RosterEntry[]; outcomeCount: number }) {
  if (roster.length === 0) return <p className="text-slate-600">Aucun étudiant ne correspond.</p>;
  const idle = roster.filter((r) => r.trace_count === 0).length;
  return (
    <>
      {idle > 0 && (
        <p className="text-niveau-encours">
          {idle === 1 ? "1 étudiant n'a encore rien déposé." : `${idle} étudiants n'ont encore rien déposé.`}
        </p>
      )}
      <div className="overflow-x-auto rounded-md border border-trait bg-white">
        <table className="w-full text-sm">
          <caption className="sr-only">Remplissage par étudiant</caption>
          <thead className="bg-papier text-left">
            <tr>
              <th scope="col" className="px-3 py-2">
                Étudiant
              </th>
              <th scope="col" className="px-3 py-2">
                Groupes
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                Traces
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                Contextualisées
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                Preuves
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                AC positionnés
              </th>
              <th scope="col" className="px-3 py-2">
                Dernier dépôt
              </th>
              <th scope="col" className="px-3 py-2">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {roster.map((r) => (
              <tr key={r.student.uuid} className={`border-t border-trait ${r.trace_count === 0 ? "bg-amber-50/60" : ""}`}>
                <th scope="row" className="px-3 py-1.5 text-left font-normal">
                  <Link to={`/etudiants/${r.student.uuid}`} className="text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis">
                    {name(r)}
                  </Link>
                </th>
                <td className="px-3 py-1.5 text-slate-600">{r.groups.join(", ")}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{r.trace_count}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">
                  {r.contextualized_count} / {r.trace_count}
                </td>
                <td className="px-3 py-1.5 text-right tabular-nums">{r.proof_count}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">
                  {r.positioned_count} / {outcomeCount}
                </td>
                <td className="px-3 py-1.5">{r.last_deposit ? formatDate(r.last_deposit) : "—"}</td>
                <td className="whitespace-nowrap px-3 py-1.5">
                  <StudentLinks situation={situation} entry={r} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
