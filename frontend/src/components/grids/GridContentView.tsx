import type { GridContent, GridCriterion, GridDescriptors, GridDimension, GridScale } from "../../lib/api/generated/model";
import { LEVEL_LABELS } from "../../lib/assessment";
import { contentOf, DESCRIPTOR_KEYS, EXPECTED_KEYS, EXPECTED_LABELS, MODE_LABELS } from "../../lib/grids";

const LEVEL_RULE: Record<(typeof DESCRIPTOR_KEYS)[number], string> = {
  nacq: "border-niveau-nacq",
  in_progress: "border-niveau-encours",
  acquired: "border-niveau-acquis",
  exceeded: "border-niveau-depasse",
};

function scaleText(scale: GridScale): string {
  return `de ${scale.min ?? 0} (${scale.min_label}) à ${scale.max ?? 10} (${scale.max_label})`;
}

function Rating({ mode, scale }: { mode: GridCriterion["mode"]; scale?: GridScale | null }) {
  const m = mode ?? "levels";
  return (
    <span className="text-xs text-slate-600">
      {MODE_LABELS[m]}
      {m === "scale" && scale && ` ${scaleText(scale)}`}
    </span>
  );
}

/** Une ligne par critère, une colonne par niveau : ce qu'on observe à chaque niveau. */
function LevelTable({
  caption,
  rows,
}: {
  caption: string;
  rows: { key: string; label: string; question?: string; descriptors?: GridDescriptors; extra?: React.ReactNode }[];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[46rem] border-collapse text-sm">
        <caption className="mb-2 text-left font-display text-lg font-semibold text-encre">{caption}</caption>
        <thead>
          <tr>
            <th scope="col" className="w-48 p-2 text-left align-bottom font-medium text-slate-600">
              <span className="sr-only">Critère</span>
            </th>
            {DESCRIPTOR_KEYS.map((k) => (
              <th key={k} scope="col" className={`border-t-4 ${LEVEL_RULE[k]} p-2 text-left font-semibold`}>
                {LEVEL_LABELS[k]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className="border-t border-trait align-top">
              <th scope="row" className="p-2 text-left font-normal">
                <span className="block font-semibold text-encre">{row.label}</span>
                {row.question && <span className="block text-slate-600">{row.question}</span>}
                {row.extra}
              </th>
              {row.descriptors ? (
                DESCRIPTOR_KEYS.map((k) => (
                  <td key={k} className="p-2 text-slate-800">
                    {row.descriptors?.[k] || <span className="text-slate-400">—</span>}
                  </td>
                ))
              ) : (
                <td colSpan={DESCRIPTOR_KEYS.length} className="p-2 text-slate-600">
                  Pas de descripteurs par niveau pour ce mode de notation.
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Expected({ criterion }: { criterion: GridCriterion }) {
  const filled = EXPECTED_KEYS.filter((k) => criterion.expected?.[k]);
  if (filled.length === 0) return null;
  return (
    <dl className="mt-1 space-y-0.5 text-xs text-slate-700">
      <dt className="font-medium">« Acquis » attendu</dt>
      {filled.map((k) => (
        <dd key={k}>
          {EXPECTED_LABELS[k]} : {criterion.expected?.[k]}
        </dd>
      ))}
    </dl>
  );
}

function criterionRow(c: GridCriterion) {
  return {
    key: c.key,
    label: c.label,
    question: c.question,
    descriptors: c.mode === "levels" || c.mode === undefined ? c.descriptors : undefined,
    extra: (
      <>
        <Rating mode={c.mode} scale={c.scale} />
        <Expected criterion={c} />
      </>
    ),
  };
}

function dimensionRow(d: GridDimension) {
  return { key: d.key, label: d.label, question: d.question, descriptors: d.descriptors };
}

/** Contenu d'une version, en lecture : critères, dimensions de lecture des AC, critères observables. */
export function GridContentView({ content }: { content: GridContent }) {
  const { criteria, dimensions, observables } = contentOf(content);
  const transversal = criteria.filter((c) => (c.block ?? "transversal") === "transversal");
  const specific = criteria.filter((c) => c.block === "specific");
  if (criteria.length + dimensions.length + observables.length === 0)
    return <p className="text-slate-600">Cette version est vide : ajoutez des critères au brouillon.</p>;
  return (
    <div className="space-y-8">
      {transversal.length > 0 && <LevelTable caption="Critères transversaux" rows={transversal.map(criterionRow)} />}
      {specific.length > 0 && <LevelTable caption="Critères propres à la SAÉ" rows={specific.map(criterionRow)} />}
      {dimensions.length > 0 && <LevelTable caption="Lire chaque AC" rows={dimensions.map(dimensionRow)} />}
      {observables.length > 0 && (
        <section aria-labelledby="titre-observables" className="space-y-2">
          <h3 id="titre-observables" className="font-display text-lg font-semibold text-encre">
            Critères observables, AC par AC
          </h3>
          <dl className="space-y-3">
            {observables.map((group) => (
              <div key={group.outcome} className="border-l-2 border-vernis pl-3">
                <dt className="font-semibold">{group.outcome}</dt>
                {group.criteria.map((c) => (
                  <dd key={c.key} className="flex flex-wrap items-baseline gap-x-2">
                    <span>{c.label}</span>
                    <Rating mode={c.mode} scale={c.scale} />
                  </dd>
                ))}
              </div>
            ))}
          </dl>
        </section>
      )}
    </div>
  );
}
