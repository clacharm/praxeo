import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ProofForm } from "../components/pae/ProofForm";
import { ContextForm } from "../components/traces/ContextForm";
import { usePageTitle } from "../hooks/usePageTitle";
import {
  getV1ProofsRetrieveQueryKey,
  useV1PortfoliosRetrieve,
  useV1ProofsRetrieve,
  v1ProofsDestroy,
} from "../lib/api/generated/endpoints/v1/v1";
import { httpStatus } from "../lib/http";
import { PROOF_STATUS_LABELS } from "../lib/pae";
import { apiErrorMessages } from "../lib/situations";
import { fileUrl, formatDate, thumbUrl, TRACE_KIND_LABELS } from "../lib/traces";

/** Une preuve : la trace (non copiée), ses AC, ses CE et l'analyse « prouver ». */
export default function ProofPage() {
  const { uuid = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const proof = useV1ProofsRetrieve(uuid);
  const portfolioId = proof.data?.portfolio ?? "";
  const portfolio = useV1PortfoliosRetrieve(portfolioId, { query: { enabled: portfolioId !== "" } });
  const [confirmRemove, setConfirmRemove] = useState(false);
  usePageTitle(proof.data ? `Preuve : ${proof.data.trace.title}` : "Preuve");

  const remove = useMutation({
    mutationFn: () => v1ProofsDestroy(uuid),
    onSuccess: () => {
      void queryClient.invalidateQueries();
      void navigate(`/pae/${portfolioId}`);
    },
  });

  if (proof.isError) {
    return (
      <p role="alert">
        {httpStatus(proof.error) === 404 ? "Cette preuve n'existe pas ou ne vous est pas accessible." : "Impossible de charger la preuve."}
      </p>
    );
  }
  const p = proof.data;
  if (!p) return <p role="status">Chargement de la preuve…</p>;
  const t = p.trace;

  return (
    <article aria-labelledby="titre-preuve" className="space-y-6">
      <p>
        <Link to={`/pae/${p.portfolio}`} className="text-sm underline">
          ← PAÉ {p.competence.short_name}
        </Link>
      </p>
      <h1 id="titre-preuve" className="text-2xl font-bold">
        Preuve : {t.title}
      </h1>
      <p className="text-slate-700">
        {p.competence.short_name} · preuve {PROOF_STATUS_LABELS[p.status]}
        {p.status === "incomplete" && " (il faut une trace contextualisée, au moins un AC et les trois réponses)"}
      </p>

      <section aria-labelledby="titre-trace-preuve" className="space-y-2 rounded border border-slate-200 p-4">
        <h2 id="titre-trace-preuve" className="text-lg font-semibold">
          La trace
        </h2>
        <p className="text-sm text-slate-700">
          {[TRACE_KIND_LABELS[t.kind], t.situation.title, formatDate(t.captured_at)].join(" · ")} ·{" "}
          <Link to={`/traces/${t.uuid}`} className="underline">
            ouvrir la trace
          </Link>
        </p>
        {t.body && <p className="whitespace-pre-line">{t.body}</p>}
        {t.url && (
          <p>
            <a href={t.url} target="_blank" rel="noopener noreferrer" className="text-praxeo-700 underline">
              {t.url}
            </a>
          </p>
        )}
        <ul className="flex flex-wrap gap-3">
          {t.files.map((f) => (
            <li key={f.id}>
              {f.mime.startsWith("image/") ? (
                <a href={fileUrl(f.sha256)} target="_blank" rel="noopener noreferrer">
                  <img src={thumbUrl(f.sha256)} alt={f.caption || "Photo de la trace"} className="h-32 rounded" />
                </a>
              ) : (
                <a href={fileUrl(f.sha256)} className="text-praxeo-700 underline">
                  {f.caption || "Télécharger le fichier"}
                </a>
              )}
            </li>
          ))}
        </ul>
        <h3 className="font-semibold">
          Contextualisation
          {t.context_status === "to_contextualize" && (
            <>
              {" "}
              <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-xs font-normal text-amber-900">à compléter</span>
            </>
          )}
        </h3>
        <ContextForm
          key={t.uuid}
          trace={t}
          onSaved={() => void queryClient.invalidateQueries({ queryKey: getV1ProofsRetrieveQueryKey(uuid) })}
        />
      </section>

      {portfolio.data ? (
        <ProofForm key={p.uuid} proof={p} portfolio={portfolio.data} />
      ) : (
        <p role="status">Chargement des AC…</p>
      )}

      {p.can_edit && (
        <div className="flex flex-wrap gap-3">
          {confirmRemove ? (
            <>
              <button type="button" className="rounded bg-red-700 px-3 py-1.5 text-white disabled:opacity-50" disabled={remove.isPending} onClick={() => remove.mutate()}>
                Confirmer le retrait
              </button>
              <button type="button" className="rounded border border-slate-300 px-3 py-1.5" onClick={() => setConfirmRemove(false)}>
                Garder la preuve
              </button>
            </>
          ) : (
            <button type="button" className="rounded border border-red-700 px-3 py-1.5 text-red-800" onClick={() => setConfirmRemove(true)}>
              Retirer du PAÉ
            </button>
          )}
          <p className="w-full text-sm text-slate-600">Retirer la preuve ne supprime pas la trace de votre bibliothèque.</p>
        </div>
      )}
      {remove.isError && <p role="alert">{apiErrorMessages(remove.error).join(" ")}</p>}
    </article>
  );
}
