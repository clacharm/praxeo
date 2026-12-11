import { NavLink } from "react-router";

import { useV1ProofsList } from "../../lib/api/generated/endpoints/v1/v1";

/** Lien « Preuves à examiner », avec le nombre de preuves soumises que l'utilisateur peut valider. */
export function ProofsLink({ className }: { className: (state: { isActive: boolean }) => string }) {
  const waiting = useV1ProofsList({ state: "submitted", reviewable: true });
  const count = waiting.data?.count ?? 0;
  return (
    <NavLink to="/preuves-a-examiner" className={className}>
      Preuves
      {count > 0 && " "}
      {count > 0 && (
        <span className="ml-1 rounded-full bg-vernis px-1.5 text-xs text-white">
          {count}{" "}
          <span className="sr-only">à examiner</span>
        </span>
      )}
    </NavLink>
  );
}
