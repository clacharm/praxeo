import { useEffect, useId, useRef, type ReactNode } from "react";

/**
 * Fenêtre modale native (`<dialog>`) : focus piégé, Échap pour fermer, fond assombri.
 * Le contenu n'est monté qu'à l'ouverture.
 */
export function Modal({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      className="m-auto w-[min(42rem,calc(100vw-2rem))] max-h-[calc(100vh-2rem)] overflow-y-auto rounded-lg border border-trait bg-white p-0 text-encre shadow-xl"
    >
      {open && (
        <div className="space-y-4 p-5">
          <div className="flex items-start justify-between gap-4">
            <h2 id={titleId} className="text-xl font-semibold">
              {title}
            </h2>
            <button type="button" onClick={onClose} className="rounded px-2 text-2xl leading-none text-slate-500 hover:text-encre" aria-label="Fermer">
              ×
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}
