import { Link } from "react-router";

import type { Trace } from "../../lib/api/generated/model";
import { formatDate, thumbUrl, TRACE_KIND_LABELS } from "../../lib/traces";

type Props = {
  traces: readonly Trace[];
  empty: string;
  /** Afficher la situation (bibliothèque) ou l'étudiant (traces d'une situation, côté équipe). */
  show: "situation" | "owner";
};

export function TraceList({ traces, empty, show }: Props) {
  if (traces.length === 0) return <p className="text-slate-600">{empty}</p>;
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {traces.map((t) => {
        const image = t.files.find((f) => f.mime.startsWith("image/"));
        return (
          <li key={t.uuid} className="flex gap-3 rounded-md border border-trait bg-white p-3">
            {image && <img src={thumbUrl(image.sha256)} alt="" className="h-16 w-16 rounded object-cover" />}
            <div className="min-w-0">
              <Link to={`/traces/${t.uuid}`} className="font-semibold text-vernis underline decoration-trait underline-offset-2 hover:decoration-vernis">
                {t.title}
              </Link>
              <p className="text-sm text-slate-700">
                {[
                  TRACE_KIND_LABELS[t.kind],
                  show === "situation" ? t.situation.title : `${t.owner.first_name} ${t.owner.last_name}`,
                  formatDate(t.captured_at),
                ].join(" · ")}
              </p>
              <p className="flex flex-wrap gap-1">
                {t.context_status === "to_contextualize" && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-900">à contextualiser</span>
                )}
                {t.uses.length > 0 && (
                  <span className="rounded bg-green-100 px-1.5 py-0.5 text-xs text-green-900">
                    preuve : {[...new Set(t.uses.map((u) => u.competence))].join(", ")}
                  </span>
                )}
              </p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
