import type { SourceEnum } from "../../lib/api/generated/model";

const LABELS: Record<SourceEnum, { text: string; title: string; className: string } | null> = {
  pn2027: null,
  pn2022: {
    text: "à vérifier",
    title: "Repris du PN 2022 : absent de la pré-version 2027",
    className: "bg-amber-100 text-amber-900",
  },
  inferred: {
    text: "à vérifier",
    title: "Déduit : absent des sources",
    className: "bg-amber-100 text-amber-900",
  },
  missing: {
    text: "à compléter",
    title: "Absent des sources disponibles",
    className: "bg-slate-200 text-slate-800",
  },
  local: {
    text: "ajout local",
    title: "Ajouté par l'administrateur : absent du référentiel national, conservé lors des imports",
    className: "bg-sky-100 text-sky-900",
  },
};

/** Signale un élément du référentiel qui ne vient pas du texte du PN 2027. */
export function SourceBadge({ source }: { source: SourceEnum }) {
  const label = LABELS[source];
  if (!label) return null;
  return (
    <span title={label.title} className={`ml-2 rounded px-1.5 py-0.5 text-xs font-medium ${label.className}`}>
      {label.text}
      <span className="sr-only"> ({label.title})</span>
    </span>
  );
}
