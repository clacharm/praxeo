import { useId, useState } from "react";

import { v1FinalsMoveBlockCreate, v1FinalsRemoveBlockCreate, v1FinalsSetCriterionCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { FinalBlock, FinalCriterionEnum, FinalPart, TemplateEnum } from "../../lib/api/generated/model";
import { LEVEL_LABELS } from "../../lib/assessment";
import { CRITERIA } from "../../lib/finals";
import { apiErrorMessages } from "../../lib/situations";
import { BUTTON_SECONDARY } from "../../lib/ui";
import { AddBlock, ProofPicker } from "./AddBlock";
import { FinalBlockView, type BlockControls } from "./FinalBlockView";
import { useFinalAction } from "./useFinalAction";

/** Réponse à un critère, dans la trame guidée. */
function CriterionAnswer({ final, part, criterion }: { final: string; part: FinalPart; criterion: (typeof CRITERIA)[number] }) {
  const id = useId();
  const saved = part.blocks.find((b) => b.criterion === criterion.key)?.text ?? "";
  const [text, setText] = useState(saved);
  const save = useFinalAction(() => v1FinalsSetCriterionCreate(final, { part: part.id, criterion: criterion.key as FinalCriterionEnum, text }));
  return (
    <form
      className="space-y-1"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate(undefined);
      }}
    >
      <label htmlFor={`${id}-texte`} className="font-semibold">
        {criterion.label}
      </label>
      <p id={`${id}-aide`} className="text-sm text-slate-600">
        {criterion.prompt}
      </p>
      <textarea
        id={`${id}-texte`}
        aria-describedby={`${id}-aide`}
        rows={4}
        className="w-full rounded-md border border-trait bg-white px-3 py-2 focus:border-vernis"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      {save.isError && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(save.error).join(" ")}
        </p>
      )}
      <div className="flex items-center gap-3">
        <button type="submit" className={`${BUTTON_SECONDARY} py-1 text-sm`} disabled={save.isPending || text === saved}>
          Enregistrer : {criterion.label}
        </button>
        {save.isSuccess && text === saved && (
          <span role="status" className="text-sm text-vernis">
            Enregistré
          </span>
        )}
      </div>
    </form>
  );
}

function BlockList({ final, blocks, controls }: { final: string; blocks: readonly FinalBlock[]; controls?: (b: FinalBlock, i: number) => BlockControls }) {
  return (
    <ul className="space-y-4">
      {blocks.map((b, i) => (
        <FinalBlockView key={b.id} final={final} block={b} controls={controls?.(b, i)} />
      ))}
    </ul>
  );
}

/** Une partie du PAÉ final (une compétence), dans la trame du document. */
export function FinalPartView({ final, part, template, editable }: { final: string; part: FinalPart; template: TemplateEnum; editable: boolean }) {
  const id = useId();
  const move = useFinalAction((vars: { block: number; position: number }) => v1FinalsMoveBlockCreate(final, vars));
  const remove = useFinalAction((block: number) => v1FinalsRemoveBlockCreate(final, { block }));
  const error = move.error ?? remove.error;
  const heading = `Compétence ${part.competence.number} : ${part.competence.short_name}`;

  // Commandes d'un bloc : dans la trame libre, l'ordre se règle ; partout, on retire.
  const controls = (ordered: boolean) =>
    editable
      ? (b: FinalBlock, i: number, all: readonly FinalBlock[]): BlockControls => ({
          onUp: ordered && i > 0 ? () => move.mutate({ block: b.id, position: i - 1 }) : undefined,
          onDown: ordered && i < all.length - 1 ? () => move.mutate({ block: b.id, position: i + 1 }) : undefined,
          onRemove: () => remove.mutate(b.id),
        })
      : undefined;
  const bind = (ordered: boolean, all: readonly FinalBlock[]) => {
    const c = controls(ordered);
    return c ? (b: FinalBlock, i: number) => c(b, i, all) : undefined;
  };

  const proofs = part.blocks.filter((b) => b.kind === "proof");
  const answers = CRITERIA.map((c) => part.blocks.find((b) => b.criterion === c.key)).filter((b): b is FinalBlock => Boolean(b));
  const others = part.blocks.filter((b) => b.kind !== "proof" && b.kind !== "criterion");

  return (
    <section aria-labelledby={`${id}-titre`} className="space-y-4 border-t border-trait pt-4">
      <header>
        <h3 id={`${id}-titre`} className="font-display text-xl font-semibold">
          {heading}
        </h3>
        <p className="text-sm text-slate-600">{part.competence.name}</p>
      </header>
      {error && (
        <p role="alert" className="text-red-800">
          {apiErrorMessages(error).join(" ")}
        </p>
      )}

      {template === "guided" ? (
        <>
          <section aria-label={`Apprentissages critiques, ${heading}`} className="space-y-1">
            <h4 className="font-semibold">Apprentissages critiques</h4>
            <ul className="space-y-0.5 text-sm">
              {part.outcomes.map((o) => (
                <li key={o.uuid}>
                  <span className="font-medium">{o.code}</span> {o.text}{" "}
                  <span className="text-slate-600">({o.current ? LEVEL_LABELS[o.current as keyof typeof LEVEL_LABELS] : "pas encore évalué"})</span>
                </li>
              ))}
            </ul>
          </section>
          <section aria-label={`Preuves, ${heading}`} className="space-y-2">
            <h4 className="font-semibold">Preuves</h4>
            {proofs.length === 0 && !editable && <p className="text-sm text-slate-600">Aucune preuve insérée.</p>}
            <BlockList final={final} blocks={proofs} controls={bind(false, proofs)} />
            {editable && <ProofPicker final={final} part={part} />}
          </section>
          <section aria-label={`Synthèse selon les 5 critères, ${heading}`} className="space-y-3">
            <h4 className="font-semibold">Synthèse selon les 5 critères</h4>
            {editable ? (
              CRITERIA.map((c) => <CriterionAnswer key={c.key} final={final} part={part} criterion={c} />)
            ) : answers.length > 0 ? (
              <BlockList final={final} blocks={answers} />
            ) : (
              <p className="text-sm text-slate-600">Synthèse pas encore rédigée.</p>
            )}
          </section>
          {(others.length > 0 || editable) && (
            <section aria-label={`Compléments, ${heading}`} className="space-y-2">
              <h4 className="font-semibold">Compléments</h4>
              <BlockList final={final} blocks={others} controls={bind(false, others)} />
              {editable && <AddBlock final={final} part={part} kinds={["text", "heading", "quote", "trace", "image"]} />}
            </section>
          )}
        </>
      ) : (
        <>
          {part.blocks.length === 0 && <p className="text-sm text-slate-600">Partie vide pour l'instant.</p>}
          <BlockList final={final} blocks={part.blocks} controls={bind(true, part.blocks)} />
          {editable && <AddBlock final={final} part={part} kinds={["text", "heading", "quote", "proof", "trace", "image", "criterion"]} />}
        </>
      )}
    </section>
  );
}
