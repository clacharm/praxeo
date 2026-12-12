import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { MySituationAssessment } from "../components/assessment/MySituationAssessment";
import { SituationForm } from "../components/situations/SituationForm";
import { AssessmentList, EnrolledStudents, FillTracking, RecentDeposits, StudentFilterBar } from "../components/situations/TeamPanels";
import { TeachingTeamEditor, TeachingTeamSummary } from "../components/situations/TeachingTeam";
import { LogbookBoard } from "../components/logbook/LogbookBoard";
import { TraceDepositButton } from "../components/traces/TraceDepositForm";
import { TraceList } from "../components/traces/TraceList";
import { Tabs, type Tab } from "../components/ui/Tabs";
import { useMe } from "../hooks/useMe";
import { usePageTitle } from "../hooks/usePageTitle";
import {
  getV1SituationsListQueryKey,
  getV1SituationsRetrieveQueryKey,
  useV1AssessmentsRosterList,
  useV1MeGroupsList,
  useV1SemestersList,
  useV1SituationsRetrieve,
  useV1TracesList,
  v1SituationsDestroy,
  v1SituationsPartialUpdate,
} from "../lib/api/generated/endpoints/v1/v1";
import type { Situation } from "../lib/api/generated/model";
import { httpStatus } from "../lib/http";
import { groupFromParam, matches, type StudentFilter } from "../lib/roster";
import { toPayload, type SituationFormValues } from "../lib/situationForm";
import { MyTeamLine, TeamsPanel } from "../components/teams/TeamsPanel";
import { apiErrorMessages, KIND_LABELS } from "../lib/situations";
import { BUTTON_SECONDARY } from "../lib/ui";

function day(iso: string | null | undefined): string {
  return iso ? new Date(`${iso}T00:00:00`).toLocaleDateString("fr-FR") : "—";
}

export default function SituationPage() {
  const { uuid = "" } = useParams();
  const situation = useV1SituationsRetrieve(uuid);
  const { me } = useMe();
  const [params, setParams] = useSearchParams();
  usePageTitle(situation.data?.title ?? "Situation");
  // Liste des étudiants : réservée à qui évalue ou dirige ; un refus masque simplement les onglets de l'équipe.
  const roster = useV1AssessmentsRosterList({ situation: uuid }, { query: { retry: false, enabled: me !== undefined && !me.is_student } });
  const followed = useV1MeGroupsList({ query: { retry: false, enabled: roster.isSuccess } });

  if (situation.isError) {
    return (
      <p role="alert">
        {httpStatus(situation.error) === 404 ? "Cette situation n'existe pas ou ne vous est pas accessible." : "Impossible de charger la situation."}
      </p>
    );
  }
  const s = situation.data;
  if (!s) return <p role="status">Chargement de la situation…</p>;
  const personal = s.origin === "personal";

  // Onglet et filtre dans l'adresse : on peut les garder en favori ou les partager.
  // Par défaut, l'enseignant voit les étudiants des groupes qu'il suit (s'il en a dans cette situation).
  const mine = (followed.data ?? []).filter((g) => g.semester === s.semester).map((g) => g.name);
  const filter: StudentFilter = { group: groupFromParam(params.get("groupe"), roster.data ?? [], mine), q: params.get("nom") ?? "" };
  function update(changes: Record<string, string>) {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        for (const [key, value] of Object.entries(changes)) {
          if (value) next.set(key, value);
          else next.delete(key);
        }
        return next;
      },
      { replace: true },
    );
  }
  const show = (tab: string) => update({ onglet: tab });

  const staff = me !== undefined && !me.is_student;
  const tabs: Tab[] = [{ id: "presentation", label: "Présentation", content: () => <Presentation situation={s} staff={staff} /> }];
  if (me?.is_student) {
    tabs.push(
      { id: "traces", label: "Mes traces", content: () => <MyTraces situation={s.uuid} /> },
      ...(personal ? [] : [{ id: "equipe", label: "Mon équipe", content: () => <TeamsPanel situation={s.uuid} me={me.uuid} /> }]),
      { id: "carnet", label: "Mon carnet", content: () => <LogbookBoard situation={s.uuid} editable period={{ start: s.starts_on, end: s.ends_on }} /> },
      { id: "evaluation", label: "Mon évaluation", content: () => <MySituationAssessment situation={s} student={me.uuid} /> },
    );
  }
  const team = roster.data;
  if (team) {
    const shown = team.filter((r) => matches(r, filter, mine));
    const bar = <StudentFilterBar roster={team} mine={mine} value={filter} onChange={(f) => update({ groupe: f.group || "tous", nom: f.q })} />;
    const students = new Set(shown.map((r) => r.student.uuid));
    // L'architecte de la situation gère l'inscription ; les enseignants qui la font vivre évaluent et suivent.
    if (s.can_edit) {
      tabs.push({
        id: "etudiants",
        label: "Étudiants",
        content: () => (
          <>
            {bar}
            <EnrolledStudents situation={s} roster={shown} onConfigure={() => show("configuration")} />
          </>
        ),
      });
    }
    tabs.push(
      {
        id: "evaluation",
        label: "Évaluation",
        content: () => (
          <>
            {bar}
            <AssessmentList situation={s.uuid} roster={shown} />
          </>
        ),
      },
      {
        id: "equipes",
        label: "Équipes",
        content: () => <TeamsPanel situation={s.uuid} me={me?.uuid ?? ""} />,
      },
      {
        id: "depots",
        label: "Derniers dépôts",
        content: () => (
          <>
            {bar}
            <RecentDeposits situation={s.uuid} students={students} />
          </>
        ),
      },
      {
        id: "suivi",
        label: "Suivi",
        content: () => (
          <>
            {bar}
            <FillTracking situation={s.uuid} roster={shown} outcomeCount={s.outcomes.length} />
          </>
        ),
      },
    );
  } else if (me && !me.is_student) {
    tabs.push({ id: "traces", label: "Traces déposées", content: () => <SituationTraces situation={s.uuid} /> });
  }
  if (s.can_edit) {
    tabs.push({ id: "configuration", label: "Configuration", content: () => <Configuration situation={s} onDone={() => show("presentation")} /> });
  }

  return (
    <article aria-labelledby="titre-situation" className="space-y-5">
      <p>
        <Link to="/situations" className="text-sm underline">
          ← Toutes les situations
        </Link>
      </p>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl space-y-1">
          <h1 id="titre-situation" className="text-3xl font-bold">
            {s.title}
          </h1>
          <p className="text-slate-700">
            {[KIND_LABELS[s.kind], s.semester_label, s.department, personal && s.owner ? `${s.owner.first_name} ${s.owner.last_name}` : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {me?.is_student && !personal && <MyTeamLine situation={s.uuid} me={me.uuid} />}
        </div>
        {me?.is_student && (
          <div className="flex flex-wrap items-center gap-4">
            <Link to="/pae" className="font-medium text-vernis underline underline-offset-2">
              Mon PAÉ
            </Link>
            <TraceDepositButton situation={s.uuid} />
          </div>
        )}
      </div>
      <Tabs label="Parties de la situation" tabs={tabs} current={params.get("onglet") ?? "presentation"} onChange={show} />
    </article>
  );
}

function Presentation({ situation: s, staff }: { situation: Situation; staff: boolean }) {
  const personal = s.origin === "personal";
  return (
    <>
      {s.description && <p className="max-w-3xl whitespace-pre-line">{s.description}</p>}
      <dl className="grid grid-cols-[max-content_1fr] gap-x-4 text-sm">
        <dt className="font-semibold">Début</dt>
        <dd>{day(s.starts_on)}</dd>
        <dt className="font-semibold">Fin</dt>
        <dd>{day(s.ends_on)}</dd>
      </dl>
      <section aria-labelledby="titre-ac" className="space-y-1">
        <h2 id="titre-ac" className="text-xl font-semibold">
          {personal ? "AC que l'étudiant pense mobiliser" : "AC visés"}
        </h2>
        {s.outcomes.length === 0 ? (
          <p className="text-slate-600">Aucun AC indiqué.</p>
        ) : (
          <ul className="space-y-0.5 text-sm">
            {s.outcomes.map((o) => (
              <li key={o.uuid}>
                <span className="font-semibold text-vernis">{o.code}</span> {o.text}
              </li>
            ))}
          </ul>
        )}
      </section>
      {s.audience && (
        <section aria-labelledby="titre-public" className="space-y-1">
          <h2 id="titre-public" className="text-xl font-semibold">
            Public
          </h2>
          {s.audience.groups.length === 0 && s.audience.students.length === 0 ? (
            <p className="text-sm">Tous les étudiants du semestre.</p>
          ) : (
            <ul className="list-inside list-disc text-sm">
              {s.audience.groups.length > 0 && <li>Groupes : {s.audience.groups.map((g) => g.name).join(", ")}</li>}
              {s.audience.students.length > 0 && (
                <li>Étudiants : {s.audience.students.map((st) => `${st.first_name} ${st.last_name}`).join(", ")}</li>
              )}
            </ul>
          )}
        </section>
      )}
      {staff && !personal && <TeachingTeamSummary situation={s.uuid} />}
    </>
  );
}

function MyTraces({ situation }: { situation: string }) {
  const traces = useV1TracesList({ situation });
  return (
    <>
      <p className="max-w-3xl text-slate-700">
        Les traces que vous reliez à des AC rejoignent votre PAÉ, sous chacun de ces AC.{" "}
        <Link to="/pae" className="font-medium text-vernis underline underline-offset-2">
          Voir mon PAÉ
        </Link>
      </p>
      {traces.isError && <p role="alert">Impossible de charger les traces.</p>}
      {traces.data ? (
        <TraceList traces={traces.data.results} show="situation" empty="Aucune trace pour l'instant : déposez la première." />
      ) : (
        !traces.isError && <p role="status">Chargement des traces…</p>
      )}
    </>
  );
}

function SituationTraces({ situation }: { situation: string }) {
  const traces = useV1TracesList({ situation });
  if (traces.isError) return <p role="alert">Impossible de charger les traces.</p>;
  if (!traces.data) return <p role="status">Chargement des traces…</p>;
  return <TraceList traces={traces.data.results} show="owner" empty="Aucune trace pour l'instant." />;
}

function Configuration({ situation: s, onDone }: { situation: Situation; onDone: () => void }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const semesters = useV1SemestersList();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [saved, setSaved] = useState(false);

  const update = useMutation({
    mutationFn: (values: SituationFormValues) => v1SituationsPartialUpdate(s.uuid, toPayload(values)),
    onSuccess: (updated) => {
      queryClient.setQueryData(getV1SituationsRetrieveQueryKey(s.uuid), updated);
      void queryClient.invalidateQueries({ queryKey: getV1SituationsListQueryKey() });
      setSaved(true);
    },
  });
  const remove = useMutation({
    mutationFn: () => v1SituationsDestroy(s.uuid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: getV1SituationsListQueryKey() });
      void navigate("/situations");
    },
  });

  return (
    <>
      {saved && (
        <p role="status" className="rounded-md bg-vernis-soft px-3 py-2 text-vernis">
          Modifications enregistrées.
        </p>
      )}
      {/* Le formulaire attend les semestres : monté sans eux, le choix du semestre resterait vide. */}
      {!semesters.data ? (
        <p role="status">Chargement…</p>
      ) : (
      <SituationForm
        key={s.uuid}
        personal={s.origin === "personal"}
        semesters={semesters.data.results}
        initial={s}
        submitLabel="Enregistrer"
        errors={update.isError ? apiErrorMessages(update.error) : []}
        pending={update.isPending}
        onSubmit={(values) => {
          setSaved(false);
          update.mutate(values);
        }}
        onCancel={() => {
          update.reset();
          onDone();
        }}
      />
      )}
      {s.origin === "institutional" && <TeachingTeamEditor situation={s.uuid} />}
      <section aria-labelledby="titre-suppression" className="space-y-2 rounded-md border border-red-200 bg-white p-4">
        <h2 id="titre-suppression" className="text-lg font-semibold text-red-900">
          Supprimer la situation
        </h2>
        <p className="text-sm text-slate-700">Impossible si des traces y sont déjà déposées.</p>
        <div className="flex flex-wrap gap-3">
          {confirmDelete ? (
            <>
              <button
                type="button"
                className="rounded-md bg-red-700 px-3.5 py-2 font-semibold text-white disabled:opacity-50"
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
              >
                Confirmer la suppression
              </button>
              <button type="button" className={BUTTON_SECONDARY} onClick={() => setConfirmDelete(false)}>
                Garder la situation
              </button>
            </>
          ) : (
            <button type="button" className="rounded-md border border-red-700 bg-white px-3.5 py-2 text-red-800" onClick={() => setConfirmDelete(true)}>
              Supprimer
            </button>
          )}
        </div>
        {remove.isError && <p role="alert">{apiErrorMessages(remove.error).join(" ")}</p>}
      </section>
    </>
  );
}
