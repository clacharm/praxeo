import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useNavigate } from "react-router";

import { useMe } from "../../hooks/useMe";
import { useV1SituationsList, v1GridsCreate } from "../../lib/api/generated/endpoints/v1/v1";
import type { Grid } from "../../lib/api/generated/model";
import { authorDepartments, canDeriveFor, currentNumber, gridErrorMessages } from "../../lib/grids";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";

type Target = "department" | "situation";

/**
 * Nouvelle grille : vide ou recopiée d'une version publiée (``source``), pour le département ou dérivée pour une SAÉ.
 * Sans ``source``, on choisit la grille de départ parmi ``grids``.
 */
export function NewGridForm({
  grids,
  source,
  initialTarget = "department",
  onClose,
}: {
  grids?: readonly Grid[];
  source?: Grid;
  initialTarget?: Target;
  onClose: () => void;
}) {
  const id = useId();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { me } = useMe();
  const roles = me?.roles ?? [];
  const departments = (me?.departments ?? []).filter((d) => authorDepartments(roles).has(d.code));
  const situations = useV1SituationsList({ kind: "sae" });
  const derivable = (situations.data?.results ?? []).filter((s) => canDeriveFor(roles, s));
  const published = (grids ?? []).filter((g) => g.current_version !== null);

  const [target, setTarget] = useState<Target>(initialTarget);
  const [title, setTitle] = useState(source ? `${source.title} (copie)` : "");
  const [department, setDepartment] = useState(source?.department ?? departments[0]?.uuid ?? "");
  const [situation, setSituation] = useState("");
  const [from, setFrom] = useState(source?.current_version ?? published.find((g) => g.is_default)?.current_version ?? "");

  const create = useMutation({
    mutationFn: () =>
      v1GridsCreate({
        title,
        ...(target === "situation" ? { situation } : { department }),
        ...(from ? { from_version: from } : {}),
      }),
    onSuccess: async (grid) => {
      await queryClient.invalidateQueries();
      void navigate(`/grilles/${grid.uuid}`);
    },
  });
  const ready = title.trim() !== "" && (target === "situation" ? situation !== "" : department !== "");

  return (
    <form
      aria-labelledby={`${id}-titre`}
      className="space-y-3 rounded-md border border-trait bg-white p-4"
      onSubmit={(e) => {
        e.preventDefault();
        create.mutate();
      }}
    >
      <h2 id={`${id}-titre`} className="font-display text-lg font-semibold">
        {source ? `Partir de « ${source.title} »` : "Nouvelle grille"}
      </h2>
      <fieldset className="flex flex-wrap gap-4">
        <legend className="mb-1 text-sm font-medium">Pour</legend>
        <label className="flex items-center gap-1">
          <input type="radio" name={`${id}-cible`} checked={target === "department"} onChange={() => setTarget("department")} />
          Le département
        </label>
        <label className="flex items-center gap-1">
          <input type="radio" name={`${id}-cible`} checked={target === "situation"} onChange={() => setTarget("situation")} disabled={derivable.length === 0} />
          Une SAÉ dont je suis l'équipe
        </label>
      </fieldset>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium">Titre</span>
          <input className={INPUT} value={title} onChange={(e) => setTitle(e.target.value)} required />
        </label>
        {target === "department" ? (
          departments.length > 1 && (
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Département</span>
              <select className={INPUT} value={department} onChange={(e) => setDepartment(e.target.value)}>
                {departments.map((d) => (
                  <option key={d.uuid} value={d.uuid}>
                    {d.name}
                  </option>
                ))}
              </select>
            </label>
          )
        ) : (
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">SAÉ</span>
            <select className={INPUT} value={situation} onChange={(e) => setSituation(e.target.value)} required>
              <option value="">Choisir la SAÉ</option>
              {derivable.map((s) => (
                <option key={s.uuid} value={s.uuid}>
                  {s.title}
                </option>
              ))}
            </select>
          </label>
        )}
        {!source && (
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Partir de</span>
            <select className={INPUT} value={from} onChange={(e) => setFrom(e.target.value)}>
              <option value="">Une grille vide</option>
              {published.map((g) => (
                <option key={g.uuid} value={g.current_version ?? ""}>
                  {g.title}, version {currentNumber(g)}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      <p className="text-sm text-slate-600">
        La grille naît en brouillon de version 1 : vous la modifiez, puis vous la publiez.
        {source && " La grille d'origine ne change pas."}
      </p>
      {create.isError && (
        <p role="alert" className="text-niveau-nacq">
          {gridErrorMessages(create.error).join(" ")}
        </p>
      )}
      <div className="flex gap-3">
        <button type="submit" className={BUTTON_PRIMARY} disabled={!ready || create.isPending}>
          Créer la grille
        </button>
        <button type="button" className={BUTTON_SECONDARY} onClick={onClose}>
          Annuler
        </button>
      </div>
    </form>
  );
}
