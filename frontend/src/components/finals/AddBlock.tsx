import { useId, useState } from "react";

import { useV1TracesList, v1FinalsAddBlockCreate, v1FinalsAddImageCreate, v1FinalsSetCriterionCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { AddBlockKindEnum, FinalCriterionEnum, FinalPart } from "../../lib/api/generated/model";
import { CRITERIA } from "../../lib/finals";
import { PROOF_STATE_LABELS } from "../../lib/pae";
import { apiErrorMessages } from "../../lib/situations";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";
import { useFinalAction } from "./useFinalAction";

type Kind = AddBlockKindEnum | "image" | "criterion";

const KIND_LABELS: Record<Kind, string> = {
  text: "Texte",
  heading: "Titre",
  quote: "Citation",
  proof: "Preuve",
  trace: "Trace",
  image: "Image",
  criterion: "Critère",
};

/** Sélecteur des preuves : seules les validées s'insèrent ; les autres sont montrées avec leur état. */
export function ProofPicker({ final, part, onDone }: { final: string; part: FinalPart; onDone?: () => void }) {
  const id = useId();
  const [proof, setProof] = useState("");
  const used = new Set(part.blocks.map((b) => b.proof?.uuid).filter(Boolean));
  const choices = part.available_proofs.filter((p) => !used.has(p.uuid));
  const add = useFinalAction(() => v1FinalsAddBlockCreate(final, { part: part.id, kind: "proof", proof }), () => {
    setProof("");
    onDone?.();
  });
  if (part.available_proofs.length === 0)
    return <p className="text-sm text-slate-600">Vous n'avez pas encore de preuve dans cette compétence. Construisez-les dans « Mon PAÉ ».</p>;
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        add.mutate(undefined);
      }}
    >
      <label className="flex flex-col text-sm" htmlFor={`${id}-preuve`}>
        Preuve à insérer
        <select id={`${id}-preuve`} className={INPUT} value={proof} onChange={(e) => setProof(e.target.value)}>
          <option value="">Choisir…</option>
          {choices.map((p) => (
            <option key={p.uuid} value={p.uuid} disabled={p.state !== "validated"}>
              {p.title}
              {p.state !== "validated" && ` (${PROOF_STATE_LABELS[p.state].toLowerCase()} : pas encore validée)`}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className={BUTTON_PRIMARY} disabled={!proof || add.isPending}>
        Insérer la preuve
      </button>
      {add.isError && (
        <p role="alert" className="w-full text-red-800">
          {apiErrorMessages(add.error).join(" ")}
        </p>
      )}
    </form>
  );
}

function TraceForm({ final, part, onDone }: { final: string; part: FinalPart; onDone: () => void }) {
  const id = useId();
  const [trace, setTrace] = useState("");
  const traces = useV1TracesList(undefined);
  const add = useFinalAction(() => v1FinalsAddBlockCreate(final, { part: part.id, kind: "trace", trace }), onDone);
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        add.mutate(undefined);
      }}
    >
      <label className="flex flex-col text-sm" htmlFor={`${id}-trace`}>
        Trace de votre bibliothèque
        <select id={`${id}-trace`} className={INPUT} value={trace} onChange={(e) => setTrace(e.target.value)}>
          <option value="">Choisir…</option>
          {traces.data?.results.map((t) => (
            <option key={t.uuid} value={t.uuid}>
              {t.title}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className={BUTTON_PRIMARY} disabled={!trace || add.isPending}>
        Insérer la trace
      </button>
      {add.isError && (
        <p role="alert" className="w-full text-red-800">
          {apiErrorMessages(add.error).join(" ")}
        </p>
      )}
    </form>
  );
}

function ImageForm({ final, part, onDone }: { final: string; part: FinalPart; onDone: () => void }) {
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [caption, setCaption] = useState("");
  const add = useFinalAction(() => v1FinalsAddImageCreate(final, { part: part.id, file: file as File, caption }), onDone);
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        add.mutate(undefined);
      }}
    >
      <label className="flex flex-col text-sm" htmlFor={`${id}-image`}>
        Image (JPEG, PNG, WebP)
        <input id={`${id}-image`} type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </label>
      <label className="flex min-w-60 flex-1 flex-col text-sm" htmlFor={`${id}-legende`}>
        Légende (facultative)
        <input id={`${id}-legende`} className={INPUT} value={caption} onChange={(e) => setCaption(e.target.value)} />
      </label>
      <button type="submit" className={BUTTON_PRIMARY} disabled={!file || add.isPending}>
        Insérer l'image
      </button>
      {add.isError && (
        <p role="alert" className="w-full text-red-800">
          {apiErrorMessages(add.error).join(" ")}
        </p>
      )}
    </form>
  );
}

function TextForm({ final, part, kind, onDone }: { final: string; part: FinalPart; kind: "text" | "heading" | "quote" | "criterion"; onDone: () => void }) {
  const id = useId();
  const [text, setText] = useState("");
  const answered = new Set(part.blocks.map((b) => b.criterion));
  const free = CRITERIA.filter((c) => !answered.has(c.key));
  const [criterion, setCriterion] = useState<FinalCriterionEnum | "">("");
  const add = useFinalAction(
    () =>
      kind === "criterion"
        ? v1FinalsSetCriterionCreate(final, { part: part.id, criterion: criterion as FinalCriterionEnum, text })
        : v1FinalsAddBlockCreate(final, { part: part.id, kind, text }),
    onDone,
  );
  return (
    <form
      className="space-y-2"
      onSubmit={(e) => {
        e.preventDefault();
        add.mutate(undefined);
      }}
    >
      {kind === "criterion" && (
        <label className="flex flex-col text-sm" htmlFor={`${id}-critere`}>
          Critère
          <select id={`${id}-critere`} className={INPUT} value={criterion} onChange={(e) => setCriterion(e.target.value as FinalCriterionEnum)}>
            <option value="">Choisir…</option>
            {free.map((c) => (
              <option key={c.key} value={c.key}>
                {c.label}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="flex flex-col text-sm" htmlFor={`${id}-texte`}>
        {kind === "criterion" ? "Réponse" : KIND_LABELS[kind]}
        {kind === "heading" ? (
          <input id={`${id}-texte`} className={INPUT} value={text} onChange={(e) => setText(e.target.value)} />
        ) : (
          <textarea id={`${id}-texte`} rows={4} className={INPUT} value={text} onChange={(e) => setText(e.target.value)} />
        )}
      </label>
      {add.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(add.error).join(" ")}
        </p>
      )}
      <button type="submit" className={BUTTON_PRIMARY} disabled={!text.trim() || (kind === "criterion" && !criterion) || add.isPending}>
        Ajouter
      </button>
    </form>
  );
}

/** Barre d'ajout en fin de partie : un bouton par type de bloc, puis le petit formulaire du type choisi. */
export function AddBlock({ final, part, kinds }: { final: string; part: FinalPart; kinds: readonly Kind[] }) {
  const [kind, setKind] = useState<Kind | null>(null);
  const close = () => setKind(null);
  return (
    <div className="space-y-2 rounded-md border border-dashed border-trait p-3">
      <div role="group" aria-label={`Ajouter un bloc à la compétence ${part.competence.number}`} className="flex flex-wrap items-center gap-2">
        <span className="text-sm text-slate-600">Ajouter :</span>
        {kinds.map((k) => (
          <button key={k} type="button" aria-pressed={kind === k} className={`${BUTTON_SECONDARY} py-1 text-sm`} onClick={() => setKind(kind === k ? null : k)}>
            {KIND_LABELS[k]}
          </button>
        ))}
      </div>
      {kind === "proof" && <ProofPicker final={final} part={part} onDone={close} />}
      {kind === "trace" && <TraceForm final={final} part={part} onDone={close} />}
      {kind === "image" && <ImageForm final={final} part={part} onDone={close} />}
      {(kind === "text" || kind === "heading" || kind === "quote" || kind === "criterion") && <TextForm key={kind} final={final} part={part} kind={kind} onDone={close} />}
    </div>
  );
}
