import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Team, TeamOverview, TraceOwner } from "../../lib/api/generated/model";
import { http } from "../../lib/http";
import { createQueryClient } from "../../lib/queryClient";
import { httpError, type RequestConfig } from "../../test/http";
import { MyTeamLine, TeamsPanel } from "./TeamsPanel";

const alice: TraceOwner = { uuid: "u-alice", first_name: "Alice", last_name: "Martin" };
const bruno: TraceOwner = { uuid: "u-bruno", first_name: "Bruno", last_name: "Petit" };
const dora: TraceOwner = { uuid: "u-dora", first_name: "Dora", last_name: "Roy" };

/** Un serveur d'équipes minimal : il garde l'état et applique les mêmes règles de base que l'API. */
function mockApi(viewer: string, manage: boolean, initial: { name: string; members: TraceOwner[] }[] = []) {
  const everyone = [alice, bruno, dora];
  let teams = initial.map((t, i) => ({ uuid: `t${i}`, ...t }));
  const calls: RequestConfig[] = [];
  const asTeam = (t: (typeof teams)[number]): Team => ({
    uuid: t.uuid,
    situation: "x1",
    name: t.name,
    members: t.members,
    can_edit: manage || t.members.some((m) => m.uuid === viewer),
    is_mine: t.members.some((m) => m.uuid === viewer),
    created_at: "2026-12-12T10:00:00Z",
  });
  vi.spyOn(http, "request").mockImplementation(async (config: RequestConfig) => {
    calls.push(config);
    const method = (config.method ?? "GET").toUpperCase();
    const url = config.url ?? "";
    const taken = () => new Set(teams.flatMap((t) => t.members.map((m) => m.uuid)));
    if (url === "/api/v1/teams/overview/") {
      const mine = teams.find((t) => t.members.some((m) => m.uuid === viewer));
      const data: TeamOverview = {
        can_manage: manage,
        can_create: manage || !mine,
        my_team: mine?.uuid ?? null,
        teams: teams.map(asTeam),
        unassigned: everyone.filter((u) => !taken().has(u.uuid)),
      };
      return { data };
    }
    if (url === "/api/v1/teams/" && method === "POST") {
      const body = config.data as { name: string; new_members: string[] };
      const ids = manage ? body.new_members : [viewer, ...body.new_members];
      teams = [...teams, { uuid: `t${teams.length}`, name: body.name, members: everyone.filter((u) => ids.includes(u.uuid)) }];
      return { data: asTeam(teams[teams.length - 1] as (typeof teams)[number]) };
    }
    const m = /^\/api\/v1\/teams\/([^/]+)\/(add-members\/|remove-member\/)?$/.exec(url);
    const team = teams.find((t) => t.uuid === m?.[1]);
    if (team && m?.[2] === "add-members/") {
      team.members = [...team.members, ...everyone.filter((u) => (config.data as { students: string[] }).students.includes(u.uuid))];
      return { data: asTeam(team) };
    }
    if (team && m?.[2] === "remove-member/") {
      team.members = team.members.filter((u) => u.uuid !== (config.data as { student: string }).student);
      if (team.members.length === 0) teams = teams.filter((t) => t !== team);
      return { data: team.members.length ? asTeam(team) : null };
    }
    if (team && method === "PATCH") {
      const name = (config.data as { name: string }).name;
      if (teams.some((t) => t !== team && t.name === name)) throw httpError(400, { name: ["Une équipe de cette situation porte déjà ce nom."] });
      team.name = name;
      return { data: asTeam(team) };
    }
    if (team && method === "DELETE") {
      teams = teams.filter((t) => t !== team);
      return { data: null };
    }
    throw httpError(404, { detail: "Introuvable." });
  });
  return calls;
}

function renderPanel(viewer: string) {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <MyTeamLine situation="x1" me={viewer} />
      <TeamsPanel situation="x1" me={viewer} />
    </QueryClientProvider>,
  );
}

describe("équipes projet", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("test_l_etudiant_forme_puis_quitte_son_equipe", async () => {
    const user = userEvent.setup();
    const calls = mockApi(alice.uuid, false);
    renderPanel(alice.uuid);

    // Sans équipe : il la forme avec un camarade (lui-même n'est pas proposé).
    const form = await screen.findByRole("form", { name: "Former mon équipe" });
    expect(within(form).queryByRole("checkbox", { name: "Alice Martin" })).not.toBeInTheDocument();
    await user.type(within(form).getByLabelText("Nom de l'équipe"), "Station A");
    await user.click(within(form).getByRole("checkbox", { name: "Bruno Petit" }));
    await user.click(within(form).getByRole("button", { name: "Créer l'équipe" }));
    expect(calls.find((c) => c.method?.toUpperCase() === "POST")?.data).toEqual({ situation: "x1", name: "Station A", new_members: [bruno.uuid] });

    // Son équipe s'affiche, avec la ligne sous le titre de la SAÉ ; le formulaire disparaît.
    const card = await screen.findByRole("article", { name: "Équipe « Station A »" });
    expect(within(within(card).getByRole("list", { name: "Membres de « Station A »" })).getByText("(vous)")).toBeInTheDocument();
    expect(screen.getByText("Équipe « Station A » avec Bruno Petit")).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Former mon équipe" })).not.toBeInTheDocument();
    expect(within(card).queryByRole("button", { name: /^Retirer/ })).not.toBeInTheDocument();
    expect(within(card).queryByRole("button", { name: "Supprimer l'équipe" })).not.toBeInTheDocument();

    // Il ajoute Dora, renomme l'équipe, puis la quitte après confirmation.
    await user.selectOptions(within(card).getByLabelText("Ajouter"), "Dora Roy");
    await user.click(within(card).getByRole("button", { name: "Ajouter à l'équipe" }));
    expect(await within(card).findByText("Dora Roy")).toBeInTheDocument();
    await user.click(within(card).getByRole("button", { name: "Renommer" }));
    const field = within(card).getByLabelText("Nom de l'équipe");
    await user.clear(field);
    await user.type(field, "Station météo");
    await user.click(within(card).getByRole("button", { name: "Renommer" }));
    const renamed = await screen.findByRole("article", { name: "Équipe « Station météo »" });
    await user.click(within(renamed).getByRole("button", { name: "Quitter l'équipe" }));
    await user.click(within(renamed).getByRole("button", { name: "Oui, quitter" }));
    expect(calls.at(-2)?.data).toEqual({ student: alice.uuid });
    expect(await screen.findByRole("form", { name: "Former mon équipe" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Équipes de la SAÉ" })).toBeInTheDocument();
    expect(screen.getByText("Alice Martin")).toBeInTheDocument(); // parmi les « sans équipe »
  });

  it("test_un_camarade_voit_les_equipes_sans_les_modifier", async () => {
    mockApi(dora.uuid, false, [{ name: "A", members: [alice, bruno] }]);
    renderPanel(dora.uuid);
    const card = await screen.findByRole("article", { name: "Équipe « A »" });
    expect(within(card).queryByRole("button", { name: "Renommer" })).not.toBeInTheDocument();
    expect(within(card).queryByLabelText("Ajouter")).not.toBeInTheDocument();
    expect(within(card).queryByRole("button", { name: "Quitter l'équipe" })).not.toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Former mon équipe" })).toBeInTheDocument();
    expect(screen.getByText("Tous vos camarades ont déjà une équipe.")).toBeInTheDocument();
  });

  it("test_l_equipe_de_la_sae_corrige", async () => {
    const user = userEvent.setup();
    const calls = mockApi("u-lead", true, [{ name: "A", members: [alice, bruno] }, { name: "B", members: [dora] }]);
    renderPanel("u-lead");
    expect(await screen.findByRole("heading", { name: "Équipes (2)" })).toBeInTheDocument();
    const a = screen.getByRole("article", { name: "Équipe « A »" });
    await user.click(within(a).getByRole("button", { name: "Retirer Bruno Petit de « A »" }));
    expect(await screen.findByText("Sans équipe (1)")).toBeInTheDocument();

    // Un nom déjà pris : le message du serveur s'affiche dans la carte.
    await user.click(within(a).getByRole("button", { name: "Renommer" }));
    const field = within(a).getByLabelText("Nom de l'équipe");
    await user.clear(field);
    await user.type(field, "B");
    await user.click(within(a).getByRole("button", { name: "Renommer" }));
    expect(await within(a).findByRole("alert")).toHaveTextContent("Une équipe de cette situation porte déjà ce nom.");

    // Créer une équipe demande au moins un étudiant ; supprimer une équipe se confirme.
    const form = screen.getByRole("form", { name: "Créer une équipe" });
    await user.type(within(form).getByLabelText("Nom de l'équipe"), "C");
    expect(within(form).getByRole("button", { name: "Créer l'équipe" })).toBeDisabled();
    await user.click(within(form).getByRole("checkbox", { name: "Bruno Petit" }));
    await user.click(within(form).getByRole("button", { name: "Créer l'équipe" }));
    expect(await screen.findByRole("article", { name: "Équipe « C »" })).toBeInTheDocument();
    const b = screen.getByRole("article", { name: "Équipe « B »" });
    await user.click(within(b).getByRole("button", { name: "Supprimer l'équipe" }));
    expect(within(b).getByText("Supprimer « B » ? Ses membres se retrouvent sans équipe.")).toBeInTheDocument();
    await user.click(within(b).getByRole("button", { name: "Oui, supprimer" }));
    await vi.waitFor(() => expect(screen.queryByRole("article", { name: "Équipe « B »" })).not.toBeInTheDocument());
    expect(calls.some((c) => c.method?.toUpperCase() === "DELETE")).toBe(true);
  });
});
