"""Tableau d'équipe partagé : chaque membre modifie les tâches de l'équipe ; les traces restent individuelles."""

from __future__ import annotations

import pytest
from django.utils import timezone

from apps.authz.roles import Role, ScopeType
from apps.logbook.models import Task
from apps.teams.models import Team
from apps.traces.models import Trace
from tests.factories import EnrollmentFactory
from tests.situations.test_situations import sae

pytestmark = [pytest.mark.django_db, pytest.mark.api]

URL = "/api/v1/tasks/"
TEAMS = "/api/v1/teams/"


def post(client, url, data):
    return client.post(url, data, content_type="application/json")


def board(client, situation, **params) -> list[str]:
    tasks = client.get(URL, {"situation": str(situation.pk), **params}).json()
    return sorted(t["title"] for t in tasks)


@pytest.fixture
def setup(client, promo):
    s = sae(promo)
    alice, bruno = promo.alice.student, promo.bruno.student
    dora = EnrollmentFactory.create(semester=promo.s1).student
    for owner, title, status, order in [(alice, "A1", "todo", 0), (alice, "A2", "todo", 1), (bruno, "B1", "todo", 0)]:
        Task.objects.create(situation=s, owner=owner, title=title, status=status, order=order).assignees.add(owner)
    return s, alice, bruno, dora


def test_le_tableau_devient_celui_de_l_equipe(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    team = post(client, TEAMS, {"situation": str(s.pk), "name": "Station", "new_members": [str(bruno.uuid)]}).json()
    # Les cartes personnelles passent dans le tableau commun, en bas de leur colonne, au nom de leur auteur.
    tasks = client.get(URL, {"situation": str(s.pk)}).json()
    assert sorted((t["title"], t["order"]) for t in tasks) == [("A1", 0), ("A2", 1), ("B1", 2)] or sorted(
        (t["title"], t["order"]) for t in tasks
    ) == [("A1", 1), ("A2", 2), ("B1", 0)]
    assert {t["team"]["name"] for t in tasks} == {"Station"}
    assert {t["title"]: [a["last_name"] for a in t["assignee_details"]] for t in tasks}["B1"] == [bruno.last_name]

    # Bruno voit le même tableau, modifie et déplace une carte d'Alice, s'en charge avec elle.
    client.force_login(bruno)
    assert board(client, s) == ["A1", "A2", "B1"]
    a1 = next(t for t in tasks if t["title"] == "A1")
    edited = client.patch(
        f"{URL}{a1['uuid']}/",
        {"title": "A1 bis", "assignees": [str(alice.uuid), str(bruno.uuid)]},
        content_type="application/json",
    )
    assert edited.status_code == 200, edited.content
    assert sorted(a["last_name"] for a in edited.json()["assignee_details"]) == sorted(
        [alice.last_name, bruno.last_name]
    )
    moved = post(client, f"{URL}{a1['uuid']}/move/", {"status": "doing", "position": 0})
    assert moved.status_code == 200, moved.content
    # Une nouvelle carte va au tableau de l'équipe, à son auteur ; Dora (hors équipe) ne peut pas s'en charger.
    created = post(client, URL, {"situation": str(s.pk), "title": "B2"}).json()
    assert (created["team"]["uuid"], [a["last_name"] for a in created["assignee_details"]]) == (
        team["uuid"],
        [bruno.last_name],
    )
    refused = client.patch(f"{URL}{created['uuid']}/", {"assignees": [str(dora.uuid)]}, content_type="application/json")
    assert refused.json() == {"assignees": ["Seuls les membres de l'équipe peuvent se charger d'une tâche."]}
    assert post(client, URL, {"situation": str(s.pk), "title": "X", "assignees": [str(dora.uuid)]}).status_code == 400

    # Le planning initial se fige une fois pour l'équipe.
    client.patch(f"{URL}{created['uuid']}/", {"planned_start": "2026-10-01"}, content_type="application/json")
    assert post(client, f"{URL}freeze/", {"situation": str(s.pk)}).status_code == 200
    client.force_login(alice)
    again = post(client, f"{URL}freeze/", {"situation": str(s.pk)})
    assert "Le planning initial de l'équipe est déjà figé" in again.json()[0]

    # L'équipe de la SAÉ lit le tableau de l'équipe depuis le carnet de chacun de ses membres.
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    client.force_login(lead)
    assert board(client, s, student=str(bruno.uuid)) == ["A1 bis", "A2", "B1", "B2"]
    assert board(client, s, student=str(dora.uuid)) == []


def test_traces_individuelles_sur_une_carte_commune(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    post(client, TEAMS, {"situation": str(s.pk), "name": "Station", "new_members": [str(bruno.uuid)]})
    a1 = Task.objects.get(title="A1")
    mine = Trace.objects.create(owner=alice, situation=s, title="Courbe d'Alice", body="x")
    theirs = Trace.objects.create(owner=bruno, situation=s, title="Plan de Bruno", body="x")
    assert (
        client.patch(f"{URL}{a1.pk}/", {"traces": [str(theirs.pk)]}, content_type="application/json").status_code == 400
    )
    linked = client.patch(f"{URL}{a1.pk}/", {"traces": [str(mine.pk)]}, content_type="application/json").json()
    assert linked["trace_details"][0]["owner"]["last_name"] == alice.last_name
    # Bruno ajoute sa trace : celle d'Alice, déjà rattachée, reste.
    client.force_login(bruno)
    both = client.patch(f"{URL}{a1.pk}/", {"traces": [str(mine.pk), str(theirs.pk)]}, content_type="application/json")
    assert both.status_code == 200, both.content
    assert sorted(t["title"] for t in both.json()["trace_details"]) == ["Courbe d'Alice", "Plan de Bruno"]


def test_quitter_ou_dissoudre_l_equipe(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    team = post(client, TEAMS, {"situation": str(s.pk), "name": "Station", "new_members": [str(bruno.uuid)]}).json()
    b1 = Task.objects.get(title="B1")
    b1.assignees.add(alice)
    # Bruno part : les cartes restent à l'équipe, il ne s'en charge plus ; son carnet personnel repart vide.
    client.force_login(bruno)
    post(client, f"{TEAMS}{team['uuid']}/remove-member/", {"student": str(bruno.uuid)})
    assert board(client, s) == []
    assert list(b1.assignees.values_list("last_name", flat=True)) == [alice.last_name]
    assert (
        client.patch(f"{URL}{b1.pk}/", {"title": "Z"}, content_type="application/json").status_code == 403
    )  # auteur : lecture seule
    Task.objects.create(situation=s, owner=bruno, title="B solo")
    # L'équipe disparaît : chaque carte revient à son auteur, Bruno retrouve B1 à côté de sa nouvelle carte.
    client.force_login(alice)
    assert post(client, f"{TEAMS}{team['uuid']}/remove-member/", {"student": str(alice.uuid)}).status_code == 204
    assert board(client, s) == ["A1", "A2"]
    client.force_login(bruno)
    assert board(client, s) == ["B solo", "B1"]
    assert Task.objects.get(title="B1").team is None
    assert list(Task.objects.get(title="B1").assignees.all()) == [bruno]


def test_une_equipe_dissoute_rend_les_cartes_a_l_equipe_actuelle_de_leur_auteur(client, promo, setup):
    s, alice, bruno, dora = setup
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    client.force_login(alice)
    first = post(client, TEAMS, {"situation": str(s.pk), "name": "Un", "new_members": [str(bruno.uuid)]}).json()
    # Alice part et fonde une autre équipe avec Dora ; puis le responsable supprime la première.
    post(client, f"{TEAMS}{first['uuid']}/remove-member/", {"student": str(alice.uuid)})
    second = post(client, TEAMS, {"situation": str(s.pk), "name": "Deux", "new_members": [str(dora.uuid)]}).json()
    client.force_login(lead)
    assert client.delete(f"{TEAMS}{first['uuid']}/").status_code == 204
    assert not Team.objects.filter(pk=first["uuid"]).exists()
    assert sorted(Task.objects.filter(team=second["uuid"]).values_list("title", flat=True)) == ["A1", "A2"]
    assert Task.objects.get(title="B1").team is None


@pytest.mark.security
def test_qui_voit_le_tableau_d_equipe(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    post(client, TEAMS, {"situation": str(s.pk), "name": "Station", "new_members": [str(bruno.uuid)]})
    a1 = Task.objects.get(title="A1")
    # Dora (même SAÉ, autre équipe ou aucune) ne voit ni ne modifie le tableau.
    client.force_login(dora)
    assert board(client, s) == []
    assert board(client, s, student=str(alice.uuid)) == []
    assert client.patch(f"{URL}{a1.pk}/", {"title": "X"}, content_type="application/json").status_code == 404
    # Le référent PAÉ qui suit Bruno voit le tableau de son équipe.
    referent = promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td2.pk)
    client.force_login(referent)
    assert board(client, s, student=str(bruno.uuid)) == ["A1", "A2", "B1"]
    assert client.patch(f"{URL}{a1.pk}/", {"title": "X"}, content_type="application/json").status_code == 403
    assert client.get(URL, {"situation": str(s.pk), "student": "nope"}).json() == []
    assert client.get(URL, {"student": str(timezone.now().year)}).json() == []


def test_carnet_personnel_et_listes_de_l_equipe_de_la_sae(client, promo, setup):
    s, alice, bruno, dora = setup
    # Sans équipe, seul l'auteur peut se charger de sa tâche.
    client.force_login(alice)
    a1 = Task.objects.get(title="A1")
    assert (
        client.patch(f"{URL}{a1.pk}/", {"assignees": [str(bruno.uuid)]}, content_type="application/json").status_code
        == 400
    )
    assert (
        client.patch(f"{URL}{a1.pk}/", {"assignees": []}, content_type="application/json").json()["assignee_details"]
        == []
    )
    assert not alice.has_perm("logbook.change_task")  # sans tâche : rien
    # Une carte sans responsable prend celui qui rejoint l'équipe.
    post(client, TEAMS, {"situation": str(s.pk), "name": "Station"})
    assert list(Task.objects.get(title="A1").assignees.all()) == [alice]
    # L'équipe de la SAÉ : toute la situation, ou le carnet d'un étudiant ; un inconnu ne donne rien.
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    client.force_login(lead)
    assert board(client, s) == ["A1", "A2", "B1"]
    assert sorted(t["title"] for t in client.get(URL, {"student": str(bruno.uuid)}).json()) == ["B1"]
    assert client.get(URL, {"situation": str(s.pk), "student": str(lead.uuid)}).json() == []
    assert client.get(URL, {"student": "8f9c1a52-0000-4000-8000-000000000000"}).json() == []
