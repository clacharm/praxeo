import { useSearchParams } from "react-router";

import { CompetenceCard } from "../components/referential/CompetenceCard";
import { AddElement, ElementControls, type Values } from "../components/referential/editing";
import { SourceBadge } from "../components/referential/SourceBadge";
import { Tabs, type Tab } from "../components/ui/Tabs";
import { useMe } from "../hooks/useMe";
import { usePageTitle } from "../hooks/usePageTitle";
import {
  useV1ProgrammesList,
  useV1ProgrammesRetrieve,
  v1ReferentialCompetencesCreate,
  v1ReferentialTracksCreate,
  v1ReferentialTracksDestroy,
  v1ReferentialTracksPartialUpdate,
} from "../lib/api/generated/endpoints/v1/v1";
import type { Competence, Programme, Track } from "../lib/api/generated/model";

const text = (v: Values, key: string) => String(v[key] ?? "");

/** Outils de l'administrateur : avertissement, parcours, nouvelle compétence. */
function AdminTools({ programme }: { programme: Programme }) {
  return (
    <section aria-labelledby="titre-administration" className="space-y-2 rounded-md border border-trait bg-white p-4 text-sm">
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

function Cards({ competences, canEdit }: { competences: readonly Competence[]; canEdit: boolean }) {
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {competences.map((c) => (
        <CompetenceCard key={c.uuid} competence={c} canEdit={canEdit} />
      ))}
    </div>
  );
}

/** Un parcours : d'abord les compétences communes à tous, puis celles qui lui sont propres. */
function TrackPanel({ programme, track }: { programme: Programme; track: Track }) {
  const common = programme.competences.filter((c) => !c.track);
  const own = programme.competences.filter((c) => c.track === track.code);
  return (
    <>
      <p className="text-slate-700">
        <strong>{track.name}</strong> : {common.length} compétence{common.length > 1 ? "s" : ""} commune
        {common.length > 1 ? "s" : ""} à tous les parcours, {own.length} propre{own.length > 1 ? "s" : ""} au parcours {track.code}.
      </p>
      <section aria-labelledby={`commun-${track.code}`} className="space-y-3">
        <h2 id={`commun-${track.code}`} className="text-2xl font-semibold">
          Commun à tous les parcours
        </h2>
        {common.length === 0 ? <p className="text-slate-600">Aucune compétence commune.</p> : <Cards competences={common} canEdit={programme.can_edit} />}
      </section>
      <section aria-labelledby={`propre-${track.code}`} className="space-y-3">
        <h2 id={`propre-${track.code}`} className="text-2xl font-semibold">
          Propre au parcours {track.code}
        </h2>
        {own.length === 0 ? <p className="text-slate-600">Aucune compétence propre à ce parcours.</p> : <Cards competences={own} canEdit={programme.can_edit} />}
      </section>
    </>
  );
}

export default function ReferentialPage() {
  usePageTitle("Référentiel");
  const { me } = useMe();
  const list = useV1ProgrammesList();
  const programmeId = list.data?.results[0]?.uuid ?? "";
  const detail = useV1ProgrammesRetrieve(programmeId, { query: { enabled: programmeId !== "" } });
  const [params, setParams] = useSearchParams();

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

  const tabs: Tab[] = programme.tracks.map((t) => ({ id: t.code, label: `Parcours ${t.code}`, content: () => <TrackPanel programme={programme} track={t} /> }));
  if (programme.can_edit) tabs.push({ id: "administration", label: "Administration", content: () => <AdminTools programme={programme} /> });
  // L'étudiant arrive sur son parcours ; sinon le premier.
  const own = me?.tracks.find((code) => programme.tracks.some((t) => t.code === code));
  const current = params.get("parcours") ?? own ?? programme.tracks[0]?.code ?? "";

  return (
    <section aria-labelledby="titre-referentiel" className="space-y-5">
      <div className="space-y-1">
        <h1 id="titre-referentiel" className="text-3xl font-bold">
          Référentiel {programme.code} · {programme.version}
        </h1>
        <p className="text-slate-700">{programme.name}</p>
      </div>
      {programme.status === "draft" && (
        <p role="note" className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          {programme.notice || "Pré-version non validée."}
        </p>
      )}
      {programme.tracks.length === 0 ? (
        <>
          {programme.can_edit && <AdminTools programme={programme} />}
          <Cards competences={programme.competences} canEdit={programme.can_edit} />
        </>
      ) : (
        <Tabs label="Parcours du référentiel" tabs={tabs} current={current} onChange={(id) => setParams({ parcours: id }, { replace: true })} />
      )}
    </section>
  );
}
