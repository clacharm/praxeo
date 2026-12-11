import { useId, useState } from "react";

import { TraceDepositButton } from "../components/traces/TraceDepositForm";
import { TraceList } from "../components/traces/TraceList";
import { useMe } from "../hooks/useMe";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1SituationsList, useV1TracesList } from "../lib/api/generated/endpoints/v1/v1";
import type { V1TracesListParams } from "../lib/api/generated/model";

/** Bibliothèque : toutes mes traces, quelle que soit la situation. */
export default function LibraryPage() {
  usePageTitle("Bibliothèque");
  const id = useId();
  const { me } = useMe();
  const [situation, setSituation] = useState("");
  const [todo, setTodo] = useState(false);
  const [used, setUsed] = useState<"" | "true" | "false">("");
  const [q, setQ] = useState("");
  const params: V1TracesListParams = {
    ...(me ? { student: me.uuid } : {}),
    ...(situation ? { situation } : {}),
    ...(todo ? { context_status: "to_contextualize" } : {}),
    ...(used ? { used: used === "true" } : {}),
    ...(q.trim() ? { q: q.trim() } : {}),
  };
  const traces = useV1TracesList(params, { query: { enabled: me !== undefined } });
  const situations = useV1SituationsList();

  return (
    <section aria-labelledby="titre-bibliotheque" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h1 id="titre-bibliotheque" className="text-3xl font-bold">
          Bibliothèque
        </h1>
        <TraceDepositButton />
      </div>
      <p className="text-slate-700">Toutes vos traces, quelle que soit la situation.</p>
      <div className="flex flex-wrap items-end gap-4">
        <div className="flex flex-col">
          <label htmlFor={`${id}-situation`}>Situation</label>
          <select id={`${id}-situation`} className="rounded border border-slate-300 px-2 py-1" value={situation} onChange={(e) => setSituation(e.target.value)}>
            <option value="">Toutes</option>
            {(situations.data?.results ?? []).map((s) => (
              <option key={s.uuid} value={s.uuid}>
                {s.title}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col">
          <label htmlFor={`${id}-q`}>Rechercher</label>
          <input id={`${id}-q`} type="search" className="rounded border border-slate-300 px-2 py-1" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="flex flex-col">
          <label htmlFor={`${id}-used`}>Utilisation</label>
          <select
            id={`${id}-used`}
            className="rounded border border-slate-300 px-2 py-1"
            value={used}
            onChange={(e) => setUsed(e.target.value as "" | "true" | "false")}
          >
            <option value="">Toutes</option>
            <option value="true">Déjà utilisées comme preuve</option>
            <option value="false">Pas encore utilisées</option>
          </select>
        </div>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={todo} onChange={(e) => setTodo(e.target.checked)} />
          À contextualiser seulement
        </label>
      </div>
      {traces.isError && <p role="alert">Impossible de charger vos traces.</p>}
      {traces.data ? (
        <TraceList traces={traces.data.results} show="situation" empty="Aucune trace pour ces critères." />
      ) : (
        !traces.isError && <p role="status">Chargement des traces…</p>
      )}
    </section>
  );
}
