import { useState } from "react";

import { CompetenceCard } from "../components/referential/CompetenceCard";
import { AddElement, ElementControls, type Values } from "../components/referential/editing";
import { SourceBadge } from "../components/referential/SourceBadge";
import { usePageTitle } from "../hooks/usePageTitle";
import {
  useV1ProgrammesList,
  useV1ProgrammesRetrieve,
  v1ReferentialCompetencesCreate,
  v1ReferentialTracksCreate,
  v1ReferentialTracksDestroy,
  v1ReferentialTracksPartialUpdate,
} from "../lib/api/generated/endpoints/v1/v1";
import type { Programme } from "../lib/api/generated/model";

const ALL = "";

const text = (v: Values, key: string) => String(v[key] ?? "");

/** Outils de l'administrateur : avertissement, parcours, nouvelle compétence. */
function AdminTools({ programme }: { programme: Programme }) {
  return (
    <section aria-labelledby="titre-administration" className="space-y-2 rounded border border-sky-300 bg-sky-50 p-4 text-sm">
      <h2 id="titre-administration" className="text-lg font-semibold">
        Administration du référentiel
      </h2>
      <p>
        Vous pouvez compléter ce référentiel et corriger ses textes. Un ajout porte la mention « ajout local » : il est conservé
        lors des imports nationaux, et ne peut être supprimé que s'il n'est relié à rien. La correction d'un élément national
        sera remplacée par le prochain import national.
      </p>
      <h3 className="font-semibold">Parcours</h3>
      <ul className="list-disc pl-5">
        {programme.tracks.map((t) => (
          <li key={t.uuid}>
            <span className="font-mono">{t.code}</span> {t.name}
            <SourceBadge source={t.source} />
            <ElementControls
              name={`le parcours ${t.code}`}
              local={t.source === "local"}
              fields={[{ name: "name", label: "Intitulé" }]}
              initial={{ name: t.name }}
              onSave={(v) => v1ReferentialTracksPartialUpdate(t.uuid, { name: text(v, "name") })}
              onDelete={() => v1ReferentialTracksDestroy(t.uuid)}
            />
          </li>
        ))}
      </ul>
      <AddElement
        label="Ajouter un parcours"
        fields={[
          { name: "code", label: "Code (ex. ESE)" },
          { name: "name", label: "Intitulé" },
        ]}
        onCreate={(v) => v1ReferentialTracksCreate({ programme: programme.uuid, code: text(v, "code"), name: text(v, "name") })}
      />
      <AddElement
        label="Ajouter une compétence"
        fields={[
          { name: "number", label: "Numéro", number: true },
          {
            name: "track",
            label: "Parcours",
            options: [{ value: "", label: "Commune à tous les parcours" }, ...programme.tracks.map((t) => ({ value: t.uuid, label: t.code }))],
          },
          { name: "short_name", label: "Nom court" },
          { name: "name", label: "Intitulé", multiline: true },
        ]}
        onCreate={(v) =>
          v1ReferentialCompetencesCreate({
            programme: programme.uuid,
            number: Number(v.number),
            track: v.track === null ? null : text(v, "track"),
            short_name: text(v, "short_name"),
            name: text(v, "name"),
          })
        }
      />
    </section>
  );
}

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

      {programme.can_edit && <AdminTools programme={programme} />}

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
          <CompetenceCard key={c.uuid} competence={c} canEdit={programme.can_edit} />
        ))}
      </div>
    </section>
  );
}
