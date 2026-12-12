import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useNavigate } from "react-router";

import {
  v1GridVersionsDestroy,
  v1GridVersionsPartialUpdate,
  v1GridVersionsPublishCreate,
} from "../../lib/api/generated/endpoints/v1/v1";
import type {
  GridCriterion,
  GridDescriptors,
  GridDimension,
  GridExpected,
  GridModeEnum,
  GridObservable,
  GridOutcomeObservables,
  GridScale,
  GridVersion,
} from "../../lib/api/generated/model";
import { LEVEL_LABELS } from "../../lib/assessment";
import {
  BLOCK_LABELS,
  contentOf,
  DESCRIPTOR_KEYS,
  EXPECTED_KEYS,
  EXPECTED_LABELS,
  gridErrorMessages,
  MAX_SPECIFIC,
  MODE_LABELS,
  newKey,
} from "../../lib/grids";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";

const LINK_BUTTON = "text-sm text-vernis underline underline-offset-2 disabled:text-slate-400 disabled:no-underline";
const DEFAULT_SCALE: GridScale = { min: 0, max: 10, min_label: "", max_label: "" };

function replaceAt<T>(list: readonly T[], index: number, item: T): T[] {
  return list.map((x, i) => (i === index ? item : x));
}

function moveAt<T>(list: readonly T[], index: number, delta: number): T[] {
  const next = [...list];
  const [item] = next.splice(index, 1);
  next.splice(index + delta, 0, item as T);
  return next;
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="font-medium">{label}</span>
      {children}
    </label>
  );
}

function DescriptorFields({ value, onChange }: { value: GridDescriptors | undefined; onChange: (v: GridDescriptors) => void }) {
  return (
    <fieldset className="grid gap-2 sm:grid-cols-2">
      <legend className="mb-1 text-sm font-medium">Ce qu'on observe à chaque niveau</legend>
      {DESCRIPTOR_KEYS.map((k) => (
        <Field key={k} label={LEVEL_LABELS[k]}>
          <textarea rows={2} className={INPUT} value={value?.[k] ?? ""} onChange={(e) => onChange({ ...value, [k]: e.target.value })} />
        </Field>
      ))}
    </fieldset>
  );
}

function ExpectedFields({ value, onChange }: { value: GridExpected | undefined; onChange: (v: GridExpected) => void }) {
  return (
    <fieldset className="grid gap-2 sm:grid-cols-3">
      <legend className="mb-1 text-sm font-medium">« Acquis » attendu selon le niveau de compétence</legend>
      {EXPECTED_KEYS.map((k) => (
        <Field key={k} label={EXPECTED_LABELS[k]}>
          <input className={INPUT} value={value?.[k] ?? ""} onChange={(e) => onChange({ ...value, [k]: e.target.value })} />
        </Field>
      ))}
    </fieldset>
  );
}

function ScaleFields({ value, onChange }: { value: GridScale; onChange: (v: GridScale) => void }) {
  return (
    <fieldset className="grid gap-2 sm:grid-cols-4">
      <legend className="mb-1 text-sm font-medium">Curseur</legend>
      <Field label="Borne basse">
        <input type="number" min={0} className={INPUT} value={value.min ?? 0} onChange={(e) => onChange({ ...value, min: Number(e.target.value) })} />
      </Field>
      <Field label="Libellé bas">
        <input className={INPUT} value={value.min_label} onChange={(e) => onChange({ ...value, min_label: e.target.value })} />
      </Field>
      <Field label="Borne haute">
        <input type="number" min={1} className={INPUT} value={value.max ?? 10} onChange={(e) => onChange({ ...value, max: Number(e.target.value) })} />
      </Field>
      <Field label="Libellé haut">
        <input className={INPUT} value={value.max_label} onChange={(e) => onChange({ ...value, max_label: e.target.value })} />
      </Field>
    </fieldset>
  );
}

/** Mode de notation, avec les bornes du curseur quand il y en a un. */
function RatingFields<T extends GridCriterion | GridObservable>({ value, onChange }: { value: T; onChange: (v: T) => void }) {
  const mode = value.mode ?? "levels";
  return (
    <>
      <Field label="Notation">
        <select
          className={INPUT}
          value={mode}
          onChange={(e) => {
            const next = e.target.value as GridModeEnum;
            onChange({ ...value, mode: next, scale: next === "scale" ? (value.scale ?? DEFAULT_SCALE) : null });
          }}
        >
          {Object.entries(MODE_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
      </Field>
      {mode === "scale" && <ScaleFields value={value.scale ?? DEFAULT_SCALE} onChange={(scale) => onChange({ ...value, scale })} />}
    </>
  );
}

/** Monter, descendre, retirer : les actions d'un élément de liste. */
function ItemActions({ label, index, count, onMove, onRemove }: { label: string; index: number; count: number; onMove: (d: number) => void; onRemove: () => void }) {
  return (
    <span className="absolute right-3 top-2 flex gap-3">
      <button type="button" className={LINK_BUTTON} disabled={index === 0} onClick={() => onMove(-1)} aria-label={`Monter ${label}`}>
        Monter
      </button>
      <button type="button" className={LINK_BUTTON} disabled={index === count - 1} onClick={() => onMove(1)} aria-label={`Descendre ${label}`}>
        Descendre
      </button>
      <button type="button" className={`${LINK_BUTTON} text-niveau-nacq`} onClick={onRemove} aria-label={`Retirer ${label}`}>
        Retirer
      </button>
    </span>
  );
}

function AddByLabel({ label, placeholder, onAdd }: { label: string; placeholder: string; onAdd: (text: string) => void }) {
  const [text, setText] = useState("");
  const id = useId();
  return (
    <div className="flex flex-wrap items-end gap-2">
      <label htmlFor={id} className="sr-only">
        {placeholder}
      </label>
      <input id={id} className={`${INPUT} min-w-64`} placeholder={placeholder} value={text} onChange={(e) => setText(e.target.value)} />
      <button
        type="button"
        className={BUTTON_SECONDARY}
        disabled={text.trim() === ""}
        onClick={() => {
          onAdd(text.trim());
          setText("");
        }}
      >
        {label}
      </button>
    </div>
  );
}

function CriterionEditor({
  value,
  onChange,
  specificFull,
}: {
  value: GridCriterion;
  onChange: (v: GridCriterion) => void;
  specificFull: boolean;
}) {
  const levels = (value.mode ?? "levels") === "levels";
  return (
    <details className="rounded-md border border-trait bg-white">
      <summary className="cursor-pointer px-3 py-2 pr-60">
        <span>
          <span className="font-semibold">{value.label || "Nouveau critère"}</span>{" "}
          <span className="text-sm text-slate-600">
            {BLOCK_LABELS[value.block ?? "transversal"]}, {MODE_LABELS[value.mode ?? "levels"].toLowerCase()}
          </span>
        </span>
      </summary>
      <div className="space-y-3 border-t border-trait px-3 py-3">
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label="Intitulé">
            <input className={INPUT} value={value.label} onChange={(e) => onChange({ ...value, label: e.target.value })} required />
          </Field>
          <Field label="Question posée">
            <input className={INPUT} value={value.question ?? ""} onChange={(e) => onChange({ ...value, question: e.target.value })} />
          </Field>
          <Field label="Bloc">
            <select className={INPUT} value={value.block ?? "transversal"} onChange={(e) => onChange({ ...value, block: e.target.value as GridCriterion["block"] })}>
              <option value="transversal">{BLOCK_LABELS.transversal}</option>
              <option value="specific" disabled={specificFull && value.block !== "specific"}>
                {BLOCK_LABELS.specific} ({MAX_SPECIFIC} au plus)
              </option>
            </select>
          </Field>
          <RatingFields value={value} onChange={onChange} />
        </div>
        {levels && <DescriptorFields value={value.descriptors} onChange={(descriptors) => onChange({ ...value, descriptors })} />}
        <ExpectedFields value={value.expected} onChange={(expected) => onChange({ ...value, expected })} />
      </div>
    </details>
  );
}

function DimensionEditor({ value, onChange }: { value: GridDimension; onChange: (v: GridDimension) => void }) {
  return (
    <details className="rounded-md border border-trait bg-white">
      <summary className="cursor-pointer px-3 py-2 pr-60">
        <span className="font-semibold">{value.label}</span>
      </summary>
      <div className="space-y-3 border-t border-trait px-3 py-3">
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label="Intitulé">
            <input className={INPUT} value={value.label} onChange={(e) => onChange({ ...value, label: e.target.value })} required />
          </Field>
          <Field label="Question posée">
            <input className={INPUT} value={value.question ?? ""} onChange={(e) => onChange({ ...value, question: e.target.value })} />
          </Field>
        </div>
        <DescriptorFields value={value.descriptors} onChange={(descriptors) => onChange({ ...value, descriptors })} />
      </div>
    </details>
  );
}

function OutcomeEditor({ value, onChange, onRemove }: { value: GridOutcomeObservables; onChange: (v: GridOutcomeObservables) => void; onRemove: () => void }) {
  const setCriteria = (criteria: GridObservable[]) => onChange({ ...value, criteria });
  return (
    <fieldset className="space-y-2 rounded-md border border-trait bg-white p-3">
      <legend className="px-1 font-semibold">{value.outcome}</legend>
      <ul className="space-y-2">
        {value.criteria.map((c, i) => (
          <li key={c.key} className="grid items-end gap-2 sm:grid-cols-[1fr_12rem_auto]">
            <Field label="Observable">
              <input className={INPUT} value={c.label} onChange={(e) => setCriteria(replaceAt(value.criteria, i, { ...c, label: e.target.value }))} required />
            </Field>
            <RatingFields value={c} onChange={(next) => setCriteria(replaceAt(value.criteria, i, next))} />
            <button
              type="button"
              className={`${LINK_BUTTON} pb-2 text-niveau-nacq`}
              aria-label={`Retirer l'observable ${c.label} de ${value.outcome}`}
              onClick={() => setCriteria(value.criteria.filter((_, j) => j !== i))}
            >
              Retirer
            </button>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <AddByLabel
          label="Ajouter l'observable"
          placeholder={`Nouvel observable pour ${value.outcome}`}
          onAdd={(label) => setCriteria([...value.criteria, { key: newKey(label, value.criteria.map((c) => c.key)), label, mode: "binary", scale: null }])}
        />
        <button type="button" className={`${LINK_BUTTON} text-niveau-nacq`} onClick={onRemove}>
          Retirer {value.outcome}
        </button>
      </div>
    </fieldset>
  );
}

type Confirm = "publish" | "abandon" | null;

/** Le brouillon d'une version : on le modifie, on l'enregistre, puis on le publie (il est alors figé). */
export function DraftEditor({ version }: { version: GridVersion }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [content, setContent] = useState(() => contentOf(version.content));
  const [note, setNote] = useState(version.note ?? "");
  const [dirty, setDirty] = useState(false);
  const [confirm, setConfirm] = useState<Confirm>(null);
  const edit = (patch: Partial<typeof content>) => {
    setContent((c) => ({ ...c, ...patch }));
    setDirty(true);
  };
  const { criteria, dimensions, observables } = content;
  const specificCount = criteria.filter((c) => c.block === "specific").length;

  const refresh = () => queryClient.invalidateQueries();
  const save = useMutation({
    mutationFn: () => v1GridVersionsPartialUpdate(version.uuid, { content, note }),
    onSuccess: () => {
      setDirty(false);
      void refresh();
    },
  });
  const publish = useMutation({
    mutationFn: async () => {
      if (dirty) await save.mutateAsync();
      return v1GridVersionsPublishCreate(version.uuid);
    },
    onSuccess: () => {
      setConfirm(null);
      void refresh();
    },
  });
  const abandon = useMutation({
    mutationFn: () => v1GridVersionsDestroy(version.uuid),
    onSuccess: async () => {
      await refresh();
      void navigate("?", { replace: true });
    },
  });
  const failure = save.error ?? publish.error ?? abandon.error;

  return (
    <form
      aria-label={`Brouillon de la version ${version.number}`}
      className="space-y-6"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <Field label="Ce qui change dans cette version">
        <textarea
          rows={2}
          className={INPUT}
          value={note}
          onChange={(e) => {
            setNote(e.target.value);
            setDirty(true);
          }}
        />
      </Field>

      <section aria-labelledby="titre-edit-criteres" className="space-y-2">
        <h3 id="titre-edit-criteres" className="font-display text-lg font-semibold text-encre">
          Critères
        </h3>
        <ul className="space-y-2">
          {criteria.map((c, i) => (
            <li key={c.key} className="relative">
              <CriterionEditor
                value={c}
                specificFull={specificCount >= MAX_SPECIFIC}
                onChange={(next) => edit({ criteria: replaceAt(criteria, i, next) })}
              />
              <ItemActions
                label={c.label}
                index={i}
                count={criteria.length}
                onMove={(d) => edit({ criteria: moveAt(criteria, i, d) })}
                onRemove={() => edit({ criteria: criteria.filter((_, j) => j !== i) })}
              />
            </li>
          ))}
        </ul>
        <AddByLabel
          label="Ajouter le critère"
          placeholder="Intitulé du nouveau critère"
          onAdd={(label) =>
            edit({ criteria: [...criteria, { key: newKey(label, criteria.map((c) => c.key)), label, block: "transversal", mode: "levels", scale: null }] })
          }
        />
      </section>

      <section aria-labelledby="titre-edit-dimensions" className="space-y-2">
        <h3 id="titre-edit-dimensions" className="font-display text-lg font-semibold text-encre">
          Lire chaque AC
        </h3>
        <ul className="space-y-2">
          {dimensions.map((d, i) => (
            <li key={d.key} className="relative">
              <DimensionEditor
                value={d}
                onChange={(next) => edit({ dimensions: replaceAt(dimensions, i, next) })}
              />
              <ItemActions
                label={d.label}
                index={i}
                count={dimensions.length}
                onMove={(delta) => edit({ dimensions: moveAt(dimensions, i, delta) })}
                onRemove={() => edit({ dimensions: dimensions.filter((_, j) => j !== i) })}
              />
            </li>
          ))}
        </ul>
        <AddByLabel
          label="Ajouter la dimension"
          placeholder="Intitulé de la nouvelle dimension"
          onAdd={(label) => edit({ dimensions: [...dimensions, { key: newKey(label, dimensions.map((d) => d.key)), label }] })}
        />
      </section>

      <section aria-labelledby="titre-edit-observables" className="space-y-2">
        <h3 id="titre-edit-observables" className="font-display text-lg font-semibold text-encre">
          Critères observables, AC par AC
        </h3>
        {observables.map((group, i) => (
          <OutcomeEditor
            key={group.outcome}
            value={group}
            onChange={(next) => edit({ observables: replaceAt(observables, i, next) })}
            onRemove={() => edit({ observables: observables.filter((_, j) => j !== i) })}
          />
        ))}
        <AddByLabel
          label="Ajouter l'AC"
          placeholder="Code de l'AC, par exemple AC11.01"
          onAdd={(code) => {
            const outcome = code.toUpperCase();
            if (!observables.some((g) => g.outcome === outcome)) edit({ observables: [...observables, { outcome, criteria: [] }] });
          }}
        />
      </section>

      {failure && (
        <div role="alert" className="rounded-md border border-niveau-nacq bg-white p-3 text-niveau-nacq">
          {gridErrorMessages(failure).map((m) => (
            <p key={m}>{m}</p>
          ))}
        </div>
      )}

      <div className="sticky bottom-0 space-y-3 border-t border-trait bg-papier py-3">
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" className={BUTTON_PRIMARY} disabled={!dirty || save.isPending}>
            Enregistrer le brouillon
          </button>
          {dirty ? (
            <span className="text-sm text-niveau-encours">Modifications non enregistrées</span>
          ) : (
            save.isSuccess && (
              <span role="status" className="text-sm text-slate-600">
                Brouillon enregistré
              </span>
            )
          )}
          <span className="ml-auto flex flex-wrap gap-3">
            {confirm === null && (
              <>
                <button type="button" className={BUTTON_SECONDARY} onClick={() => setConfirm("publish")}>
                  Publier la version {version.number}
                </button>
                {version.number > 1 && (
                  <button type="button" className={`${LINK_BUTTON} text-niveau-nacq`} onClick={() => setConfirm("abandon")}>
                    Abandonner ce brouillon
                  </button>
                )}
              </>
            )}
          </span>
        </div>
        {confirm === "publish" && (
          <div role="group" aria-label="Confirmer la publication" className="space-y-2 rounded-md border border-vernis bg-vernis-soft p-3">
            <p>Une fois publiée, la version {version.number} ne change plus : les évaluations s'y référeront telle quelle. Pour la faire évoluer, on crée une nouvelle version.</p>
            <span className="flex gap-3">
              <button type="button" className={BUTTON_PRIMARY} disabled={publish.isPending} onClick={() => publish.mutate()}>
                Oui, publier
              </button>
              <button type="button" className={BUTTON_SECONDARY} onClick={() => setConfirm(null)}>
                Annuler
              </button>
            </span>
          </div>
        )}
        {confirm === "abandon" && (
          <div role="group" aria-label="Confirmer l'abandon" className="space-y-2 rounded-md border border-niveau-nacq bg-white p-3">
            <p>Le brouillon de la version {version.number} sera supprimé. La version {version.number - 1} reste en vigueur.</p>
            <span className="flex gap-3">
              <button type="button" className={BUTTON_PRIMARY} disabled={abandon.isPending} onClick={() => abandon.mutate()}>
                Oui, abandonner
              </button>
              <button type="button" className={BUTTON_SECONDARY} onClick={() => setConfirm(null)}>
                Garder le brouillon
              </button>
            </span>
          </div>
        )}
      </div>
    </form>
  );
}
