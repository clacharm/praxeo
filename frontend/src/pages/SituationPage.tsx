import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { SituationForm } from "../components/situations/SituationForm";
import { AssessmentRoster } from "../components/assessment/AssessmentRoster";
import { MySituationAssessment } from "../components/assessment/MySituationAssessment";
import { TraceDepositButton } from "../components/traces/TraceDepositForm";
import { TraceList } from "../components/traces/TraceList";
import { useMe } from "../hooks/useMe";
import { toPayload, type SituationFormValues } from "../lib/situationForm";
import { usePageTitle } from "../hooks/usePageTitle";
import {
  getV1SituationsListQueryKey,
  getV1SituationsRetrieveQueryKey,
  useV1SemestersList,
  useV1SituationsRetrieve,
  useV1TracesList,
  v1SituationsDestroy,
  v1SituationsPartialUpdate,
} from "../lib/api/generated/endpoints/v1/v1";
import { httpStatus } from "../lib/http";
import { apiErrorMessages, KIND_LABELS } from "../lib/situations";

export default function SituationPage() {
  const { uuid = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const situation = useV1SituationsRetrieve(uuid);
  const semesters = useV1SemestersList();
  const traces = useV1TracesList({ situation: uuid });
  const { me } = useMe();
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  usePageTitle(situation.data?.title ?? "Situation");

  const update = useMutation({
    mutationFn: (values: SituationFormValues) => v1SituationsPartialUpdate(uuid, toPayload(values)),
    onSuccess: (updated) => {
      queryClient.setQueryData(getV1SituationsRetrieveQueryKey(uuid), updated);
      void queryClient.invalidateQueries({ queryKey: getV1SituationsListQueryKey() });
      setEditing(false);
    },
  });
  const remove = useMutation({
    mutationFn: () => v1SituationsDestroy(uuid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: getV1SituationsListQueryKey() });
      void navigate("/situations");
    },
  });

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

  return (
    <article aria-labelledby="titre-situation" className="space-y-4">
      <p>
        <Link to="/situations" className="text-sm underline">
          ← Toutes les situations
        </Link>
      </p>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h1 id="titre-situation" className="max-w-3xl text-3xl font-bold">
          {s.title}
        </h1>
        {me?.is_student && <TraceDepositButton situation={s.uuid} />}
      </div>
      <p className="text-slate-700">
        {[KIND_LABELS[s.kind], s.semester_label, s.department, personal && s.owner ? `${s.owner.first_name} ${s.owner.last_name}` : null]
          .filter(Boolean)
          .join(" · ")}
      </p>

      {editing ? (
        <SituationForm
          personal={personal}
          semesters={semesters.data?.results ?? []}
          initial={s}
          submitLabel="Enregistrer"
          errors={update.isError ? apiErrorMessages(update.error) : []}
          pending={update.isPending}
          onSubmit={(values) => update.mutate(values)}
          onCancel={() => {
            setEditing(false);
            update.reset();
          }}
        />
      ) : (
        <>
          {s.description && <p className="whitespace-pre-line">{s.description}</p>}
          <dl className="grid grid-cols-[max-content_1fr] gap-x-4 text-sm">
            <dt className="font-semibold">Début</dt>
            <dd>{s.starts_on ? new Date(`${s.starts_on}T00:00:00`).toLocaleDateString("fr-FR") : "—"}</dd>
            <dt className="font-semibold">Fin</dt>
            <dd>{s.ends_on ? new Date(`${s.ends_on}T00:00:00`).toLocaleDateString("fr-FR") : "—"}</dd>
          </dl>
          <section aria-labelledby="titre-ac">
            <h2 id="titre-ac" className="text-lg font-semibold">
              {personal ? "AC que l'étudiant pense mobiliser" : "AC visés"}
            </h2>
            {s.outcomes.length === 0 ? (
              <p className="text-slate-600">Aucun AC indiqué.</p>
            ) : (
              <ul className="list-inside list-disc text-sm">
                {s.outcomes.map((o) => (
                  <li key={o.uuid}>
                    <span className="font-mono">{o.code}</span> {o.text}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {s.audience && (
            <section aria-labelledby="titre-public">
              <h2 id="titre-public" className="text-lg font-semibold">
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
          {s.can_edit && (
            <div className="flex flex-wrap gap-3">
              <button type="button" className="rounded bg-praxeo-700 px-3 py-1.5 text-white" onClick={() => setEditing(true)}>
                Modifier
              </button>
              {confirmDelete ? (
                <>
                  <button
                    type="button"
                    className="rounded bg-red-700 px-3 py-1.5 text-white disabled:opacity-50"
                    disabled={remove.isPending}
                    onClick={() => remove.mutate()}
                  >
                    Confirmer la suppression
                  </button>
                  <button type="button" className="rounded border border-slate-300 px-3 py-1.5" onClick={() => setConfirmDelete(false)}>
                    Garder la situation
                  </button>
                </>
              ) : (
                <button type="button" className="rounded border border-red-700 px-3 py-1.5 text-red-800" onClick={() => setConfirmDelete(true)}>
                  Supprimer
                </button>
              )}
            </div>
          )}
          {remove.isError && <p role="alert">{apiErrorMessages(remove.error).join(" ")}</p>}
        </>
      )}

      {me?.is_student && <MySituationAssessment situation={s} student={me.uuid} />}
      {me && !me.is_student && <AssessmentRoster situation={s.uuid} />}
      <section aria-labelledby="titre-traces" className="space-y-2">
        <h2 id="titre-traces" className="text-lg font-semibold">
          {me?.is_student ? "Mes traces de cette situation" : "Traces déposées"}
        </h2>
        {traces.isError && <p>Impossible de charger les traces.</p>}
        {traces.data && (
          <TraceList traces={traces.data.results} show={me?.is_student ? "situation" : "owner"} empty="Aucune trace pour l'instant." />
        )}
      </section>
    </article>
  );
}
