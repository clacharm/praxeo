import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";

import {
  getV1TeamsOverviewRetrieveQueryKey,
  useV1TeamsOverviewRetrieve,
  v1TeamsAddMembersCreate,
  v1TeamsCreate,
  v1TeamsDestroy,
  v1TeamsPartialUpdate,
  v1TeamsRemoveMemberCreate,
} from "../../lib/api/generated/endpoints/v1/v1";
import type { Team, TraceOwner } from "../../lib/api/generated/model";
import { apiErrorMessages } from "../../lib/situations";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, INPUT } from "../../lib/ui";

const fullName = (u: TraceOwner) => `${u.first_name} ${u.last_name}`;

/** Une mutation qui recharge la vue d'ensemble des équipes, et ses messages d'erreur. */
function useTeamMutation<T>(situation: string, fn: (vars: T) => Promise<unknown>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: getV1TeamsOverviewRetrieveQueryKey({ situation }) }),
  });
}

/**
 * Équipes projet d'une SAÉ. L'étudiant forme la sienne avec des camarades du public et peut la quitter ;
 * le responsable et les enseignants de la SAÉ corrigent toutes les équipes. La SAÉ est en groupe, le PAÉ reste individuel.
 */
export function TeamsPanel({ situation, me }: { situation: string; me: string }) {
  const overview = useV1TeamsOverviewRetrieve({ situation });
  if (overview.isError) return <p role="alert">Impossible de charger les équipes.</p>;
  if (!overview.data) return <p role="status">Chargement des équipes…</p>;
  const { can_manage: canManage, can_create: canCreate, my_team: myTeam, teams, unassigned } = overview.data;
  const mine = teams.find((t) => t.uuid === myTeam);
  const others = teams.filter((t) => t.uuid !== myTeam);

  return (
    <div className="space-y-6">
      <p className="max-w-3xl text-slate-700">
        {canManage
          ? "Les étudiants forment leurs équipes. Vous pouvez créer une équipe, ajouter ou retirer un étudiant, renommer ou supprimer une équipe."
          : "La SAÉ se fait en équipe : vous partagez le travail, mais votre PAÉ, vos traces et votre évaluation restent les vôtres."}
      </p>

      {mine && (
        <section aria-labelledby="titre-mon-equipe" className="space-y-2">
          <h3 id="titre-mon-equipe" className="text-lg font-semibold">
            Mon équipe
          </h3>
          <TeamCard team={mine} me={me} canManage={canManage} unassigned={unassigned} situation={situation} />
        </section>
      )}

      {/* L'étudiant forme d'abord son équipe ; l'équipe de la SAÉ voit d'abord les équipes existantes. */}
      {canCreate && !canManage && <NewTeam situation={situation} me={me} canManage={false} unassigned={unassigned} />}

      {others.length > 0 && (
        <section aria-labelledby="titre-equipes" className="space-y-2">
          <h3 id="titre-equipes" className="text-lg font-semibold">
            {canManage ? `Équipes (${others.length})` : mine ? "Les autres équipes" : "Équipes de la SAÉ"}
          </h3>
          <ul className="grid gap-3 md:grid-cols-2">
            {others.map((t) => (
              <li key={t.uuid}>
                <TeamCard team={t} me={me} canManage={canManage} unassigned={unassigned} situation={situation} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {teams.length === 0 && !canCreate && <p className="text-slate-600">Aucune équipe pour l'instant.</p>}
      {canManage && <NewTeam situation={situation} me={me} canManage unassigned={unassigned} />}

      {unassigned.length > 0 && (
        <section aria-labelledby="titre-sans-equipe" className="space-y-1">
          <h3 id="titre-sans-equipe" className="font-semibold">
            Sans équipe ({unassigned.length})
          </h3>
          <p className="text-sm text-slate-700">{unassigned.map(fullName).join(", ")}</p>
        </section>
      )}
    </div>
  );
}

function TeamCard({
  team,
  me,
  canManage,
  unassigned,
  situation,
}: {
  team: Team;
  me: string;
  canManage: boolean;
  unassigned: readonly TraceOwner[];
  situation: string;
}) {
  const [renaming, setRenaming] = useState(false);
  const [confirm, setConfirm] = useState<"leave" | "delete" | null>(null);
  const [adding, setAdding] = useState("");
  const [name, setName] = useState(team.name);
  const addId = useId();
  const rename = useTeamMutation(situation, (n: string) => v1TeamsPartialUpdate(team.uuid, { name: n }));
  const add = useTeamMutation(situation, (student: string) => v1TeamsAddMembersCreate(team.uuid, { students: [student] }));
  const remove = useTeamMutation(situation, (student: string) => v1TeamsRemoveMemberCreate(team.uuid, { student }));
  const destroy = useTeamMutation(situation, () => v1TeamsDestroy(team.uuid));
  const errors = [rename, add, remove, destroy].filter((m) => m.isError).flatMap((m) => apiErrorMessages(m.error));

  return (
    <article aria-label={`Équipe « ${team.name} »`} className={`space-y-3 rounded-lg border p-3 ${team.is_mine ? "border-vernis/50 bg-vernis-soft" : "border-trait bg-white"}`}>
      {renaming ? (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            rename.mutate(name, { onSuccess: () => setRenaming(false) });
          }}
        >
          <label className="sr-only" htmlFor={`${addId}-nom`}>
            Nom de l'équipe
          </label>
          <input id={`${addId}-nom`} className={INPUT} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required />
          <button type="submit" className={BUTTON_PRIMARY} disabled={rename.isPending}>
            Renommer
          </button>
          <button type="button" className={BUTTON_SECONDARY} onClick={() => setRenaming(false)}>
            Annuler
          </button>
        </form>
      ) : (
        <h4 className="flex flex-wrap items-baseline gap-x-3 font-semibold">
          {team.name}
          {team.can_edit && (
            <button type="button" className="text-sm font-normal text-vernis underline underline-offset-2" onClick={() => setRenaming(true)}>
              Renommer
            </button>
          )}
        </h4>
      )}

      <ul aria-label={`Membres de « ${team.name} »`} className="space-y-1">
        {team.members.map((m) => (
          <li key={m.uuid} className="flex flex-wrap items-center justify-between gap-2">
            <span>
              {fullName(m)}
              {m.uuid === me && <span className="text-slate-600"> (vous)</span>}
            </span>
            {canManage && (
              <button
                type="button"
                className="text-sm text-slate-600 underline underline-offset-2"
                onClick={() => remove.mutate(m.uuid)}
                aria-label={`Retirer ${fullName(m)} de « ${team.name} »`}
              >
                Retirer
              </button>
            )}
          </li>
        ))}
      </ul>

      {team.can_edit && unassigned.length > 0 && (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (adding) add.mutate(adding, { onSuccess: () => setAdding("") });
          }}
        >
          <label htmlFor={addId} className="text-sm">
            Ajouter
          </label>
          <select id={addId} className={INPUT} value={adding} onChange={(e) => setAdding(e.target.value)}>
            <option value="">— un étudiant sans équipe —</option>
            {unassigned.map((u) => (
              <option key={u.uuid} value={u.uuid}>
                {fullName(u)}
              </option>
            ))}
          </select>
          <button type="submit" className={BUTTON_SECONDARY} disabled={!adding || add.isPending}>
            Ajouter à l'équipe
          </button>
        </form>
      )}

      {(team.is_mine || canManage) && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          {confirm ? (
            <>
              <span>{confirm === "leave" ? `Quitter « ${team.name} » ?` : `Supprimer « ${team.name} » ? Ses membres se retrouvent sans équipe.`}</span>
              <button
                type="button"
                className="font-semibold text-red-800 underline underline-offset-2"
                onClick={() => (confirm === "leave" ? remove.mutate(me) : destroy.mutate(undefined))}
              >
                {confirm === "leave" ? "Oui, quitter" : "Oui, supprimer"}
              </button>
              <button type="button" className="underline underline-offset-2" onClick={() => setConfirm(null)}>
                Annuler
              </button>
            </>
          ) : (
            <>
              {team.is_mine && (
                <button type="button" className="text-slate-700 underline underline-offset-2" onClick={() => setConfirm("leave")}>
                  Quitter l'équipe
                </button>
              )}
              {canManage && (
                <button type="button" className="text-red-800 underline underline-offset-2" onClick={() => setConfirm("delete")}>
                  Supprimer l'équipe
                </button>
              )}
            </>
          )}
        </div>
      )}

      {errors.length > 0 && (
        <p role="alert" className="text-sm text-red-800">
          {errors.join(" ")}
        </p>
      )}
    </article>
  );
}

function NewTeam({ situation, me, canManage, unassigned }: { situation: string; me: string; canManage: boolean; unassigned: readonly TraceOwner[] }) {
  const id = useId();
  const [name, setName] = useState("");
  const [chosen, setChosen] = useState<string[]>([]);
  const create = useTeamMutation(situation, () => v1TeamsCreate({ situation, name: name.trim(), new_members: chosen }));
  const candidates = unassigned.filter((u) => u.uuid !== me);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate(undefined, {
      onSuccess: () => {
        setName("");
        setChosen([]);
      },
    });
  };
  const toggle = (uuid: string) => setChosen((c) => (c.includes(uuid) ? c.filter((x) => x !== uuid) : [...c, uuid]));

  return (
    <form onSubmit={submit} aria-labelledby={`${id}-titre`} className="space-y-3 rounded-lg border border-dashed border-trait bg-white p-3">
      <h3 id={`${id}-titre`} className="font-semibold">
        {canManage ? "Créer une équipe" : "Former mon équipe"}
      </h3>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-nom`} className="text-sm font-medium">
          Nom de l'équipe
        </label>
        <input id={`${id}-nom`} className={`${INPUT} max-w-sm`} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required />
      </div>
      {candidates.length > 0 ? (
        <fieldset className="space-y-1">
          <legend className="text-sm font-medium">{canManage ? "Étudiants" : "Camarades qui travaillent avec vous"}</legend>
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            {candidates.map((u) => (
              <label key={u.uuid} className="flex items-center gap-1.5 text-sm">
                <input type="checkbox" checked={chosen.includes(u.uuid)} onChange={() => toggle(u.uuid)} />
                {fullName(u)}
              </label>
            ))}
          </div>
          {!canManage && <p className="text-xs text-slate-600">Vous faites partie de l'équipe. Vous pourrez ajouter des camarades ensuite.</p>}
        </fieldset>
      ) : (
        <p className="text-sm text-slate-600">Tous vos camarades ont déjà une équipe.</p>
      )}
      <button type="submit" className={BUTTON_PRIMARY} disabled={create.isPending || !name.trim() || (canManage && chosen.length === 0)}>
        Créer l'équipe
      </button>
      {create.isError && (
        <p role="alert" className="text-sm text-red-800">
          {apiErrorMessages(create.error).join(" ")}
        </p>
      )}
    </form>
  );
}

/** Une ligne sous le titre de la SAÉ : l'équipe de l'étudiant et ses coéquipiers. */
export function MyTeamLine({ situation, me }: { situation: string; me: string }) {
  const overview = useV1TeamsOverviewRetrieve({ situation }, { query: { retry: false } });
  const mine = overview.data?.teams.find((t) => t.uuid === overview.data?.my_team);
  if (!mine) return null;
  const mates = mine.members.filter((m) => m.uuid !== me);
  return (
    <p className="text-slate-700">
      Équipe « {mine.name} »{mates.length > 0 ? ` avec ${mates.map(fullName).join(", ")}` : ""}
    </p>
  );
}
