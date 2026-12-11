import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useNavigate } from "react-router";

import { getV1TracesListQueryKey, v1TracesCreate } from "../../lib/api/generated/endpoints/v1/v1";
import { apiErrorMessages } from "../../lib/situations";
import { NO_LINKS, type TraceLinks } from "../../lib/traces";
import { TraceLinksPicker } from "./TraceLinksPicker";

/** Dépôt d'une trace dans une situation : texte, lien, fichiers (photos, PDF, texte). */
export function TraceDepositForm({ situation }: { situation: string }) {
  const id = useId();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // Un même envoi répété (double clic, nouvelle tentative) ne crée pas de doublon.
  const [clientUuid] = useState(() => crypto.randomUUID());
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [url, setUrl] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [links, setLinks] = useState<TraceLinks>(NO_LINKS);
  const [showLinks, setShowLinks] = useState(false); // le référentiel n'est chargé qu'à l'ouverture
  const [localError, setLocalError] = useState("");

  const deposit = useMutation({
    mutationFn: () =>
      v1TracesCreate({ situation, title: title.trim(), body, url: url.trim(), client_uuid: clientUuid, files, ...links }),
    onSuccess: (trace) => {
      void queryClient.invalidateQueries({ queryKey: getV1TracesListQueryKey() });
      void navigate(`/traces/${trace.uuid}`);
    },
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!title.trim()) return setLocalError("Le titre est obligatoire.");
    if (!body.trim() && !url.trim() && files.length === 0) {
      return setLocalError("Ajoutez un texte, un lien ou au moins un fichier.");
    }
    setLocalError("");
    deposit.mutate();
  }

  const errors = localError ? [localError] : deposit.isError ? apiErrorMessages(deposit.error) : [];

  return (
    <form onSubmit={submit} noValidate aria-labelledby={`${id}-titre`} className="space-y-3 rounded border border-slate-200 p-4">
      <h2 id={`${id}-titre`} className="text-lg font-semibold">
        Déposer une trace
      </h2>
      <div className="flex flex-col">
        <label htmlFor={`${id}-title`}>Titre</label>
        <input id={`${id}-title`} className="rounded border border-slate-300 px-2 py-1" value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>
      <div className="flex flex-col">
        <label htmlFor={`${id}-body`}>Texte</label>
        <textarea id={`${id}-body`} rows={3} className="rounded border border-slate-300 px-2 py-1" value={body} onChange={(e) => setBody(e.target.value)} />
      </div>
      <div className="flex flex-col">
        <label htmlFor={`${id}-url`}>Lien</label>
        <input id={`${id}-url`} type="url" className="rounded border border-slate-300 px-2 py-1" value={url} onChange={(e) => setUrl(e.target.value)} />
      </div>
      <div className="flex flex-col">
        <label htmlFor={`${id}-files`}>Fichiers (photos, PDF, texte ; 10 au plus)</label>
        <input
          id={`${id}-files`}
          type="file"
          multiple
          accept="image/*,.heic,application/pdf,text/plain"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
        />
      </div>
      <details className="rounded border border-slate-200 p-2" onToggle={(e) => setShowLinks(e.currentTarget.open)}>
        <summary className="cursor-pointer font-medium">Ce que cette trace montre (facultatif)</summary>
        <p className="my-2 text-sm text-slate-600">
          Cochez les AC, composantes essentielles et situations professionnelles de votre PAÉ que cette trace illustre. Vous
          les retrouverez en construisant votre PAÉ.
        </p>
        {showLinks && <TraceLinksPicker value={links} onChange={setLinks} />}
      </details>
      {errors.length > 0 && (
        <ul role="alert" className="list-inside list-disc text-red-800">
          {errors.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      )}
      <button type="submit" disabled={deposit.isPending} className="rounded bg-praxeo-700 px-3 py-1.5 text-white disabled:opacity-50">
        {deposit.isPending ? "Envoi en cours…" : "Déposer"}
      </button>
    </form>
  );
}
