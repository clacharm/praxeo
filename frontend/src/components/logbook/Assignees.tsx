import type { TraceOwner } from "../../lib/api/generated/model";
import { initials } from "../../lib/logbook";

/** Pastilles d'initiales des membres de l'équipe qui se chargent d'une tâche. */
export function Assignees({ people, className = "" }: { people: readonly TraceOwner[]; className?: string }) {
  if (people.length === 0) return null;
  const names = people.map((p) => `${p.first_name} ${p.last_name}`).join(", ");
  return (
    <span className={`inline-flex items-center gap-0.5 ${className}`}>
      <span className="sr-only">Qui s'en charge : {names}</span>
      {people.map((p) => (
        <span
          key={p.uuid}
          aria-hidden="true"
          title={`${p.first_name} ${p.last_name}`}
          className="inline-flex size-6 items-center justify-center rounded-full bg-encre text-[10px] font-semibold tracking-wide text-white"
        >
          {initials(p)}
        </span>
      ))}
    </span>
  );
}
