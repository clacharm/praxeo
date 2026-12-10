import { useState } from "react";

import { CompetenceCard } from "../components/referential/CompetenceCard";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1ProgrammesList, useV1ProgrammesRetrieve } from "../lib/api/generated/endpoints/v1/v1";

const ALL = "";

export default function ReferentialPage() {
  usePageTitle("Référentiel");
  const list = useV1ProgrammesList();
  const programmeId = list.data?.results[0]?.uuid ?? "";
  const detail = useV1ProgrammesRetrieve(programmeId, { query: { enabled: programmeId !== "" } });
  const [track, setTrack] = useState(ALL);

  if (list.isError || detail.isError) {
    return <p role="alert">Impossible de charger le référentiel.</p>;
  }
  if (list.isSuccess && !programmeId) {
    return <p>Aucun référentiel n'est encore chargé.</p>;
  }
  const programme = detail.data;
  if (!programme) {
    return <p role="status">Chargement du référentiel…</p>;
  }

  const competences = programme.competences.filter((c) => track === ALL || !c.track || c.track === track);

  return (
    <section aria-labelledby="titre-referentiel" className="space-y-4">
      <h1 id="titre-referentiel" className="text-2xl font-bold">
        Référentiel {programme.code} · {programme.version}
      </h1>
      <p className="text-slate-700">{programme.name}</p>
      {programme.status === "draft" && (
        <p role="note" className="rounded border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          {programme.notice || "Pré-version non validée."}
        </p>
      )}

      <fieldset className="flex flex-wrap gap-4">
        <legend className="mb-1 font-semibold">Parcours</legend>
        {[{ code: ALL, name: "Tous les parcours" }, ...programme.tracks].map((t) => (
          <label key={t.code || "all"} className="flex items-center gap-1">
            <input type="radio" name="parcours" value={t.code} checked={track === t.code} onChange={() => setTrack(t.code)} />
            {t.code ? `${t.code} (${t.name})` : t.name}
          </label>
        ))}
      </fieldset>

      <div className="grid gap-4 md:grid-cols-2">
        {competences.map((c) => (
          <CompetenceCard key={c.uuid} competence={c} />
        ))}
      </div>
    </section>
  );
}
