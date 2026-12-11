import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { getV1TracesListQueryKey, useV1SituationsList, v1TracesCreate } from "../../lib/api/generated/endpoints/v1/v1";
import { apiErrorMessages } from "../../lib/situations";
import { NO_LINKS, type TraceLinks } from "../../lib/traces";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";
import { Modal } from "../ui/Modal";
import { TraceLinksPicker } from "./TraceLinksPicker";

/** Bouton « Déposer une trace » et sa fenêtre modale. Sans situation imposée, on la choisit dans la fenêtre. */
export function TraceDepositButton({ situation, className = BUTTON_PRIMARY }: { situation?: string; className?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className={className} onClick={() => setOpen(true)}>
        <span aria-hidden="true" className="text-lg leading-none">
          +
        </span>
        Déposer une trace
      </button>
      <Modal open={open} title="Déposer une trace" onClose={() => setOpen(false)}>
        <TraceDepositForm situation={situation} onCancel={() => setOpen(false)} />
      </Modal>
    </>
  );
}

/** Dépôt d'une trace dans une situation : texte, lien, fichiers (photos, PDF, texte). */
export function TraceDepositForm({ situation: fixed, onCancel }: { situation?: string; onCancel?: () => void }) {
  const id = useId();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // Un même envoi répété (double clic, nouvelle tentative) ne crée pas de doublon.
  const [clientUuid] = useState(() => crypto.randomUUID());
  const [chosen, setChosen] = useState("");
  const situation = fixed ?? chosen;
  const situations = useV1SituationsList({}, { query: { enabled: fixed === undefined } });
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [url, setUrl] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [links, setLinks] = useState<TraceLinks>(NO_LINKS);
  const [showLinks, setShowLinks] = useState(false); // le référentiel n'est chargé qu'à l'ouverture
  const [localError, setLocalError] = useState("");
  const titleRef = useRef<HTMLInputElement>(null);
  // Dans une situation imposée, le curseur va directement au titre (autoFocus est proscrit par le lint).
  useEffect(() => {
    if (fixed !== undefined) titleRef.current?.focus();
  }, [fixed]);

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
    if (!situation) return setLocalError("Choisissez la situation de cette trace.");
    if (!title.trim()) return setLocalError("Le titre est obligatoire.");
    if (!body.trim() && !url.trim() && files.length === 0) {
      return setLocalError("Ajoutez un texte, un lien ou au moins un fichier.");
    }
    setLocalError("");
    deposit.mutate();
  }

  const errors = localError ? [localError] : deposit.isError ? apiErrorMessages(deposit.error) : [];

  return (
    <form onSubmit={submit} noValidate aria-label="Déposer une trace" className="space-y-4">
      {fixed === undefined && (
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-situation`} className="font-medium">
            Situation
          </label>
          <select id={`${id}-situation`} className={INPUT} value={chosen} onChange={(e) => setChosen(e.target.value)}>
            <option value="">Choisir une situation</option>
            {(situations.data?.results ?? []).map((s) => (
              <option key={s.uuid} value={s.uuid}>
                {s.title}
              </option>
            ))}
          </select>
        </div>
      )}
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-title`} className="font-medium">
          Titre
        </label>
        <input id={`${id}-title`} ref={titleRef} className={INPUT} value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-body`} className="font-medium">
          Texte
        </label>
        <textarea id={`${id}-body`} rows={4} className={INPUT} value={body} onChange={(e) => setBody(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-url`} className="font-medium">
          Lien
        </label>
        <input id={`${id}-url`} type="url" className={INPUT} value={url} onChange={(e) => setUrl(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-files`} className="font-medium">
          Fichiers <span className="font-normal text-slate-600">(photos, PDF, texte ; 10 au plus)</span>
        </label>
        <input
          id={`${id}-files`}
          type="file"
          multiple
          accept="image/*,.heic,application/pdf,text/plain"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
        />
      </div>
      <details className="rounded-md border border-trait p-3" onToggle={(e) => setShowLinks(e.currentTarget.open)}>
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
      <div className="flex flex-wrap justify-end gap-3 border-t border-trait pt-4">
        {onCancel && (
          <button type="button" className={BUTTON_SECONDARY} onClick={onCancel}>
            Annuler
          </button>
        )}
        <button type="submit" disabled={deposit.isPending} className={BUTTON_PRIMARY}>
          {deposit.isPending ? "Envoi en cours…" : "Déposer la trace"}
        </button>
      </div>
    </form>
  );
}
