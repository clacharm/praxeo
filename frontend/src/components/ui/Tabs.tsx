import { useId, useRef, type ReactNode } from "react";

export type Tab = { id: string; label: string; content: () => ReactNode };

/**
 * Onglets accessibles (motif ARIA « tabs ») : flèches gauche/droite, Début et Fin pour passer d'un onglet
 * à l'autre, Tab pour entrer dans le panneau. Seul le panneau affiché est monté.
 */
export function Tabs({ label, tabs, current, onChange }: { label: string; tabs: readonly Tab[]; current: string; onChange: (id: string) => void }) {
  const base = useId();
  const refs = useRef(new Map<string, HTMLButtonElement>());
  const active = tabs.find((t) => t.id === current) ?? tabs[0];
  if (!active) return null;

  function move(event: React.KeyboardEvent, index: number) {
    const last = tabs.length - 1;
    const target = { ArrowRight: index === last ? 0 : index + 1, ArrowLeft: index === 0 ? last : index - 1, Home: 0, End: last }[event.key];
    const tab = target === undefined ? undefined : tabs[target];
    if (!tab) return;
    event.preventDefault();
    onChange(tab.id);
    refs.current.get(tab.id)?.focus();
  }

  return (
    <div>
      <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-trait">
        {tabs.map((t, i) => {
          const selected = t.id === active.id;
          return (
            <button
              key={t.id}
              ref={(el) => {
                if (el) refs.current.set(t.id, el);
                else refs.current.delete(t.id);
              }}
              type="button"
              role="tab"
              id={`${base}-${t.id}`}
              aria-selected={selected}
              aria-controls={`${base}-${t.id}-panneau`}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(t.id)}
              onKeyDown={(e) => move(e, i)}
              className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2 ${
                selected ? "border-vernis font-semibold text-vernis" : "border-transparent text-slate-700 hover:border-trait hover:text-encre"
              }`}
            >
              {t.label}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" id={`${base}-${active.id}-panneau`} aria-labelledby={`${base}-${active.id}`} tabIndex={0} className="space-y-4 pt-5 focus:outline-none">
        {active.content()}
      </div>
    </div>
  );
}
