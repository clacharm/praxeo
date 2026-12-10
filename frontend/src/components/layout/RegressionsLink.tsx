import { NavLink } from "react-router";

import { useV1RegressionsList } from "../../lib/api/generated/endpoints/v1/v1";

/** Lien « Régressions », avec le nombre de régressions en attente de décision. */
export function RegressionsLink() {
  const pending = useV1RegressionsList({ pending: true });
  const count = pending.data?.count ?? 0;
  return (
    <NavLink to="/regressions" className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
      Régressions
      {count > 0 && " "}
      {count > 0 && (
        <span className="ml-1 rounded-full bg-red-700 px-1.5 text-xs text-white">
          {count}{" "}
          <span className="sr-only">en attente</span>
        </span>
      )}
    </NavLink>
  );
}
