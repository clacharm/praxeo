import { Link } from "react-router";

import type { Proof } from "../../lib/api/generated/model";
import { PROOF_STATUS_LABELS } from "../../lib/pae";
import { thumbUrl } from "../../lib/traces";

export function ProofList({ proofs, empty }: { proofs: readonly Proof[]; empty: string }) {
  if (proofs.length === 0) return <p className="text-slate-600">{empty}</p>;
  return (
    <ul className="space-y-3">
      {proofs.map((p) => {
        const image = p.trace.files.find((f) => f.mime.startsWith("image/"));
        return (
          <li key={p.uuid} className="flex gap-3 rounded border border-slate-200 p-3">
            {image && <img src={thumbUrl(image.sha256)} alt="" className="h-16 w-16 rounded object-cover" />}
            <div className="min-w-0 space-y-1">
              <Link to={`/preuves/${p.uuid}`} className="font-semibold text-praxeo-700 underline">
                {p.trace.title}
              </Link>
              <p className="text-sm text-slate-700">{p.trace.situation.title}</p>
              <p className="flex flex-wrap gap-1 text-xs">
                {p.outcomes.map((o) => (
                  <span key={o.uuid} className="rounded bg-praxeo-50 px-1.5 py-0.5 text-praxeo-700" title={o.text}>
                    {o.code}
                  </span>
                ))}
                <span
                  className={
                    p.status === "complete"
                      ? "rounded bg-green-100 px-1.5 py-0.5 text-green-900"
                      : "rounded bg-amber-100 px-1.5 py-0.5 text-amber-900"
                  }
                >
                  {PROOF_STATUS_LABELS[p.status]}
                </span>
              </p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
