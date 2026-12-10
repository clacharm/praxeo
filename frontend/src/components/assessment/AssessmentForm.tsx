import { useMutation } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";

import {
  useV1AssessmentsAssessorsList,
  v1AssessmentsCreate,
  v1AssessmentsPartialUpdate,
  v1AssessmentsPublishCreate,
} from "../../lib/api/generated/endpoints/v1/v1";
import type { Assessment, AssessmentLevelEnum, CriterionEnum, Proof, Situation } from "../../lib/api/generated/model";
import { CRITERIA, DEFAULT_AXES, expectedAxes, LEVEL_LABELS, LEVELS } from "../../lib/assessment";
import { errorPayload } from "../../lib/http";
import { apiErrorMessages } from "../../lib/situations";

type Line = { level: AssessmentLevelEnum | ""; comment: string; proofs: string[] };
type AxisDraft = { text: string; outcomes: string[] };
type CriterionDraft = { level: AssessmentLevelEnum | ""; comment: string };
type Regression = { code: "regression"; outcomes: string[]; detail: string };

const EMPTY_LINE: Line = { level: "", comment: "", proofs: [] };

function initialLines(situation: Situation, draft?: Assessment): Record<string, Line> {
  return Object.fromEntries(
    situation.outcomes.map((o) => {
      const line = draft?.outcomes.find((l) => l.outcome.uuid === o.uuid);
      return [o.uuid, { level: line?.level ?? "", comment: line?.comment ?? "", proofs: [...(line?.proofs ?? [])] }];
    }),
  );
}

function initialCriteria(draft?: Assessment): Record<CriterionEnum, CriterionDraft> {
  return Object.fromEntries(
    CRITERIA.map((c) => {
      const line = draft?.criteria.find((l) => l.criterion === c.key);
      return [c.key, { level: line?.level ?? "", comment: line?.comment ?? "" }];
    }),
  ) as Record<CriterionEnum, CriterionDraft>;
}

function toggle(list: readonly string[], value: string): string[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

type Props = {
  situation: Situation;
  student: string;
  /** Utilisateur connecté : toujours co-évaluateur de ce qu'il enregistre. */
  me: string;
  draft?: Assessment;
  proofs: readonly Proof[];
  onSaved: (assessment: Assessment) => void;
};

/** Évaluation d'un étudiant dans une SAÉ : AC visés, axes, critères formatifs ; brouillon puis publication. */
export function AssessmentForm({ situation, student, me, draft, proofs, onSaved }: Props) {
  const id = useId();
  const colleagues = useV1AssessmentsAssessorsList({ student }, { query: { retry: false } });
  const [coAssessors, setCoAssessors] = useState<string[]>(
    () => draft?.assessors.map((a) => a.uuid).filter((u) => u !== me) ?? [],
  );
  const codeToUuid = new Map(situation.outcomes.map((o) => [o.code, o.uuid]));
  const [lines, setLines] = useState(() => initialLines(situation, draft));
  const [axes, setAxes] = useState<AxisDraft[]>(
    () => draft?.axes.map((a) => ({ text: a.text, outcomes: a.outcomes.map((c) => codeToUuid.get(c) ?? c) })) ?? [],
  );
  const [criteria, setCriteria] = useState(() => initialCriteria(draft));
  const [comment, setComment] = useState(draft?.comment ?? "");
  const [uuid, setUuid] = useState(draft?.uuid);
  const [status, setStatus] = useState("");
  const [regression, setRegression] = useState<Regression | null>(null);
  const [confirming, setConfirming] = useState(false);
  const confirmButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (confirming) confirmButton.current?.focus();
  }, [confirming]);

  const lineOf = (outcome: string): Line => lines[outcome] ?? EMPTY_LINE;
  const evaluated = situation.outcomes.filter((o) => lineOf(o.uuid).level !== "");
  const payload = () => ({
    assessors: [me, ...coAssessors],
    comment,
    outcomes: evaluated.map((o) => ({
      outcome: o.uuid,
      level: lineOf(o.uuid).level as AssessmentLevelEnum,
      comment: lineOf(o.uuid).comment,
      proofs: lineOf(o.uuid).proofs,
    })),
    criteria: CRITERIA.filter((c) => criteria[c.key].level !== "").map((c) => ({
      criterion: c.key,
      level: criteria[c.key].level as AssessmentLevelEnum,
      comment: criteria[c.key].comment,
    })),
    axes: axes
      .filter((a) => a.text.trim() !== "")
      .map((a) => ({ text: a.text, outcomes: a.outcomes.filter((o) => lineOf(o).level) })),
  });

  const save = async (): Promise<Assessment> => {
    const saved = uuid
      ? await v1AssessmentsPartialUpdate(uuid, payload())
      : await v1AssessmentsCreate({ student, situation: situation.uuid, ...payload() });
    setUuid(saved.uuid);
    return saved;
  };

  const saveDraft = useMutation({
    mutationFn: save,
    onSuccess: (saved) => {
      setStatus("Brouillon enregistré.");
      onSaved(saved);
    },
  });
  const publish = useMutation({
    mutationFn: async (confirm: boolean) => {
      const saved = await save();
      return v1AssessmentsPublishCreate(saved.uuid, { confirm_regression: confirm });
    },
    onSuccess: (published) => {
      setRegression(null);
      setStatus("Évaluation publiée.");
      onSaved(published);
    },
    onError: (error) => {
      const data = errorPayload<Partial<Regression>>(error);
      setRegression(data?.code === "regression" ? (data as Regression) : null);
    },
  });
  const changed = () => {
    setStatus("");
    setConfirming(false);
  };
  const pending = saveDraft.isPending || publish.isPending;
  const error = publish.isError && !regression ? publish.error : saveDraft.isError ? saveDraft.error : null;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        saveDraft.mutate();
      }}
      className="space-y-6"
    >
      <fieldset className="space-y-4">
        <legend className="text-lg font-semibold">Apprentissages critiques visés</legend>
        {situation.outcomes.length === 0 && <p className="text-slate-600">Cette situation ne vise aucun AC.</p>}
        {situation.outcomes.map((o) => {
          const line = lineOf(o.uuid);
          const count = axes.filter((a) => a.text.trim() && a.outcomes.includes(o.uuid)).length;
          const [low, high] = line.level ? DEFAULT_AXES[line.level] : [0, 0];
          const set = (patch: Partial<Line>) => {
            setLines({ ...lines, [o.uuid]: { ...line, ...patch } });
            changed();
          };
          return (
            <div key={o.uuid} className="space-y-2 rounded border border-slate-200 p-3">
              <p>
                <span className="font-semibold">{o.code}</span> {o.text}
              </p>
              <div role="radiogroup" aria-label={`Niveau ${o.code}`} className="flex flex-wrap gap-3">
                {LEVELS.map((level) => (
                  <label key={level} className="flex items-center gap-1">
                    <input type="radio" name={`${id}-${o.uuid}`} checked={line.level === level} onChange={() => set({ level })} />
                    {LEVEL_LABELS[level]}
                  </label>
                ))}
                <label className="flex items-center gap-1 text-slate-600">
                  <input type="radio" name={`${id}-${o.uuid}`} checked={line.level === ""} onChange={() => set({ level: "" })} />
                  Non évalué
                </label>
              </div>
              {line.level && (
                <p className={count < low || count > high ? "text-sm text-amber-900" : "text-sm text-slate-600"}>
                  Axes attendus : {expectedAxes(line.level)} · saisis : {count}
                  {line.level === "exceeded" && " · commentaire obligatoire"}
                </p>
              )}
              <label className="flex flex-col">
                <span className="text-sm">Commentaire {o.code}</span>
                <textarea rows={2} className="rounded border border-slate-300 px-2 py-1" value={line.comment} onChange={(e) => set({ comment: e.target.value })} />
              </label>
              {proofs.length > 0 && (
                <fieldset className="text-sm">
                  <legend>Preuves appuyant l'évaluation de {o.code}</legend>
                  {proofs.map((p) => (
                    <label key={p.uuid} className="mr-4 inline-flex items-center gap-1">
                      <input type="checkbox" checked={line.proofs.includes(p.uuid)} onChange={() => set({ proofs: toggle(line.proofs, p.uuid) })} />
                      {p.trace.title} ({p.competence.short_name})
                    </label>
                  ))}
                </fieldset>
              )}
            </div>
          );
        })}
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="text-lg font-semibold">Axes d'amélioration</legend>
        <p className="text-sm text-slate-600">Un axe peut porter sur plusieurs AC : il compte pour chacun.</p>
        {axes.map((axis, index) => (
          <div key={index} className="space-y-1 rounded border border-slate-200 p-3">
            <label className="flex flex-col">
              <span className="text-sm">Axe {index + 1}</span>
              <input
                className="rounded border border-slate-300 px-2 py-1"
                value={axis.text}
                onChange={(e) => {
                  setAxes(axes.map((a, i) => (i === index ? { ...a, text: e.target.value } : a)));
                  changed();
                }}
              />
            </label>
            <div className="flex flex-wrap gap-3 text-sm">
              {evaluated.map((o) => (
                <label key={o.uuid} className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={axis.outcomes.includes(o.uuid)}
                    onChange={() => {
                      setAxes(axes.map((a, i) => (i === index ? { ...a, outcomes: toggle(a.outcomes, o.uuid) } : a)));
                      changed();
                    }}
                  />
                  {o.code}
                </label>
              ))}
              <button
                type="button"
                className="text-red-800 underline"
                onClick={() => {
                  setAxes(axes.filter((_, i) => i !== index));
                  changed();
                }}
              >
                Retirer l'axe {index + 1}
              </button>
            </div>
          </div>
        ))}
        <button type="button" className="rounded border border-praxeo-700 px-3 py-1" onClick={() => setAxes([...axes, { text: "", outcomes: [] }])}>
          Ajouter un axe
        </button>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="text-lg font-semibold">Critères transversaux (formatif)</legend>
        {CRITERIA.map((c) => (
          <div key={c.key} className="flex flex-wrap items-center gap-3">
            <label htmlFor={`${id}-${c.key}`} className="w-48 font-semibold">
              {c.label}
            </label>
            <select
              id={`${id}-${c.key}`}
              aria-describedby={`${id}-${c.key}-aide`}
              className="rounded border border-slate-300 px-2 py-1"
              value={criteria[c.key].level}
              onChange={(e) => {
                setCriteria({ ...criteria, [c.key]: { ...criteria[c.key], level: e.target.value as AssessmentLevelEnum | "" } });
                changed();
              }}
            >
              <option value="">Non évalué</option>
              {LEVELS.map((level) => (
                <option key={level} value={level}>
                  {LEVEL_LABELS[level]}
                </option>
              ))}
            </select>
            <span id={`${id}-${c.key}-aide`} className="text-sm text-slate-600">
              Acquis : {c.hint}
            </span>
          </div>
        ))}
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="text-lg font-semibold">Co-évaluateurs</legend>
        <p className="text-sm text-slate-600">
          L'évaluation est commune : chaque co-évaluateur peut la compléter. Seul un responsable de la situation ou de la
          compétence la publie.
        </p>
        {(colleagues.data ?? []).filter((c) => c.uuid !== me).length === 0 ? (
          <p className="text-sm text-slate-600">Aucun autre personnel du département.</p>
        ) : (
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {(colleagues.data ?? [])
              .filter((c) => c.uuid !== me)
              .map((c) => (
                <label key={c.uuid} className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={coAssessors.includes(c.uuid)}
                    onChange={() => {
                      setCoAssessors(toggle(coAssessors, c.uuid));
                      changed();
                    }}
                  />
                  {c.first_name} {c.last_name}
                </label>
              ))}
          </div>
        )}
      </fieldset>

      <label className="flex flex-col">
        <span className="text-lg font-semibold">Commentaire général</span>
        <textarea
          rows={3}
          className="rounded border border-slate-300 px-2 py-1"
          value={comment}
          onChange={(e) => {
            setComment(e.target.value);
            changed();
          }}
        />
      </label>

      {error && (
        <ul role="alert" className="list-inside list-disc text-red-800">
          {apiErrorMessages(error).map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
      {regression && (
        <div role="alert" className="space-y-2 rounded border border-red-700 bg-red-50 p-3">
          <p>
            {regression.detail} ({regression.outcomes.join(", ")})
          </p>
          <button type="button" disabled={pending} className="rounded bg-red-700 px-3 py-1.5 text-white" onClick={() => publish.mutate(true)}>
            Confirmer la régression et publier
          </button>
        </div>
      )}
      {status && <p role="status">{status}</p>}
      {confirming && (
        <div role="alertdialog" aria-labelledby={`${id}-confirmer`} className="space-y-2 rounded border border-praxeo-700 bg-praxeo-50 p-3">
          <p id={`${id}-confirmer`}>Publier définitivement ? L'étudiant verra l'évaluation, qui ne se modifiera plus.</p>
          <div className="flex flex-wrap gap-3">
            <button
              ref={confirmButton}
              type="button"
              disabled={pending}
              className="rounded bg-praxeo-700 px-3 py-1.5 text-white disabled:opacity-50"
              onClick={() => {
                setConfirming(false);
                publish.mutate(false);
              }}
            >
              Confirmer la publication
            </button>
            <button type="button" className="rounded border border-slate-400 px-3 py-1.5" onClick={() => setConfirming(false)}>
              Annuler
            </button>
          </div>
        </div>
      )}
      <div className="flex flex-wrap gap-3">
        <button type="submit" disabled={pending} className="rounded border border-praxeo-700 px-3 py-1.5 disabled:opacity-50">
          Enregistrer le brouillon
        </button>
        <button
          type="button"
          disabled={pending || confirming}
          className="rounded bg-praxeo-700 px-3 py-1.5 text-white disabled:opacity-50"
          onClick={() => {
            setStatus("");
            setRegression(null);
            setConfirming(true);
          }}
        >
          Publier l'évaluation
        </button>
      </div>
      <p className="text-sm text-slate-600">Une évaluation publiée est définitive : l'étudiant la voit, elle ne se modifie plus.</p>
    </form>
  );
}
