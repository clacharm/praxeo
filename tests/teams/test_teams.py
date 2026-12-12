"""Équipes projet d'une SAÉ : les étudiants les forment, l'équipe de la SAÉ les corrige ; une équipe par étudiant."""

from __future__ import annotations

import pytest

from apps.authz.roles import Role, ScopeType
from apps.teams.models import Team, TeamMember
from tests.factories import EnrollmentFactory
from tests.situations.test_situations import personal, sae

pytestmark = [pytest.mark.django_db, pytest.mark.api]

URL = "/api/v1/teams/"


def post(client, path, data):
    return client.post(f"{URL}{path}", data, content_type="application/json")


def names(team: dict) -> list[str]:
    return [m["last_name"] for m in team["members"]]


@pytest.fixture
def setup(promo):
    s = sae(promo)
    dora = EnrollmentFactory.create(semester=promo.s1).student
    return s, promo.alice.student, promo.bruno.student, dora


def test_l_etudiant_forme_son_equipe(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    overview = client.get(f"{URL}overview/", {"situation": str(s.pk)}).json()
    assert (overview["can_manage"], overview["can_create"], overview["my_team"], overview["teams"]) == (
        False,
        True,
        None,
        [],
    )
    assert {u["uuid"] for u in overview["unassigned"]} == {str(alice.uuid), str(bruno.uuid), str(dora.uuid)}

    response = post(client, "", {"situation": str(s.pk), "name": " Station A ", "new_members": [str(bruno.uuid)]})
    assert response.status_code == 201, response.content
    team = response.json()
    assert (team["name"], team["can_edit"], team["is_mine"]) == ("Station A", True, True)
    assert sorted(names(team)) == sorted([alice.last_name, bruno.last_name])  # le créateur en fait partie

    # Un membre ajoute un camarade du public, renomme l'équipe ; il ne peut pas la supprimer.
    added = post(client, f"{team['uuid']}/add-members/", {"students": [str(dora.uuid)]})
    assert added.status_code == 200, added.content
    assert len(added.json()["members"]) == 3
    renamed = client.patch(f"{URL}{team['uuid']}/", {"name": "Station météo"}, content_type="application/json")
    assert renamed.json()["name"] == "Station météo"
    assert client.delete(f"{URL}{team['uuid']}/").status_code == 403

    overview = client.get(f"{URL}overview/", {"situation": str(s.pk)}).json()
    assert (overview["can_create"], overview["my_team"], overview["unassigned"]) == (False, team["uuid"], [])

    # Chacun peut quitter ; le dernier qui part fait disparaître l'équipe.
    assert post(client, f"{team['uuid']}/remove-member/", {"student": str(bruno.uuid)}).status_code == 403
    left = post(client, f"{team['uuid']}/remove-member/", {"student": str(alice.uuid)})
    assert sorted(names(left.json())) == sorted([bruno.last_name, dora.last_name])
    assert (
        post(client, f"{team['uuid']}/add-members/", {"students": [str(alice.uuid)]}).status_code == 403
    )  # plus membre : elle voit l'équipe, sans la modifier
    client.force_login(bruno)
    post(client, f"{team['uuid']}/remove-member/", {"student": str(bruno.uuid)})
    client.force_login(dora)
    assert post(client, f"{team['uuid']}/remove-member/", {"student": str(dora.uuid)}).status_code == 204
    assert not Team.objects.exists()


def test_regles_de_composition(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    team = post(client, "", {"situation": str(s.pk), "name": "A"}).json()
    client.force_login(bruno)
    # Une équipe par étudiant et par SAÉ ; seulement le public de la SAÉ ; nom unique ; nom requis.
    taken = post(client, "", {"situation": str(s.pk), "name": "B", "new_members": [str(alice.uuid)]})
    assert taken.status_code == 400
    assert "est déjà dans l'équipe « A »" in taken.json()["members"][0]
    outsider = post(client, "", {"situation": str(s.pk), "name": "B", "new_members": [str(promo.chloe.student.uuid)]})
    assert "ne fait pas partie du public" in outsider.json()["members"][0]
    assert post(client, "", {"situation": str(s.pk), "name": "a"}).json() == {
        "name": ["Une équipe de cette situation porte déjà ce nom."]
    }
    assert "name" in post(client, "", {"situation": str(s.pk), "name": "  "}).json()
    assert TeamMember.objects.count() == 1  # rien n'a été créé à moitié
    # Une situation personnelle n'a pas d'équipe ; une équipe ne change pas de situation ; on n'ajoute pas par PATCH.
    mine = personal(promo.bruno)
    assert "situation" in post(client, "", {"situation": str(mine.pk), "name": "Solo"}).json()
    client.force_login(alice)
    other = sae(promo, title="SAÉ 1.02")
    patch = client.patch(f"{URL}{team['uuid']}/", {"situation": str(other.pk)}, content_type="application/json")
    assert patch.status_code == 400
    patch = client.patch(f"{URL}{team['uuid']}/", {"new_members": [str(dora.uuid)]}, content_type="application/json")
    assert "new_members" in patch.json()


def test_l_equipe_de_la_sae_corrige(client, promo, setup):
    s, alice, bruno, dora = setup
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    client.force_login(alice)
    team = post(client, "", {"situation": str(s.pk), "name": "A", "new_members": [str(bruno.uuid)]}).json()
    client.force_login(lead)
    overview = client.get(f"{URL}overview/", {"situation": str(s.pk)}).json()
    assert (overview["can_manage"], overview["can_create"], overview["my_team"]) == (True, True, None)
    assert [u["last_name"] for u in overview["unassigned"]] == [dora.last_name]
    assert overview["teams"][0]["can_edit"] is True
    # Il retire Bruno, crée une équipe pour lui et Dora, supprime l'équipe d'Alice.
    assert post(client, f"{team['uuid']}/remove-member/", {"student": str(bruno.uuid)}).status_code == 200
    assert post(client, f"{team['uuid']}/remove-member/", {"student": str(dora.uuid)}).json() == {
        "student": ["Cet étudiant n'est pas dans l'équipe."]
    }
    member = TeamMember.objects.get(student=alice)
    assert (str(member.team), str(member)) == ("A", f"{alice} · A")
    assert post(client, "", {"situation": str(s.pk), "name": "B"}).json() == {
        "new_members": ["Choisissez au moins un étudiant."]
    }
    created = post(client, "", {"situation": str(s.pk), "name": "B", "new_members": [str(bruno.uuid), str(dora.uuid)]})
    assert sorted(names(created.json())) == sorted([bruno.last_name, dora.last_name])
    assert client.delete(f"{URL}{team['uuid']}/").status_code == 204
    assert [t["name"] for t in client.get(URL, {"situation": str(s.pk)}).json()] == ["B"]


@pytest.mark.security
def test_qui_voit_et_qui_ecrit(client, promo, setup):
    s, alice, bruno, dora = setup
    client.force_login(alice)
    team = post(client, "", {"situation": str(s.pk), "name": "A"}).json()
    # Un camarade voit l'équipe, sans pouvoir la modifier.
    client.force_login(bruno)
    seen = client.get(f"{URL}overview/", {"situation": str(s.pk)}).json()["teams"][0]
    assert (seen["can_edit"], seen["is_mine"]) == (False, False)
    assert client.patch(f"{URL}{team['uuid']}/", {"name": "X"}, content_type="application/json").status_code == 403
    assert post(client, f"{team['uuid']}/add-members/", {"students": [str(bruno.uuid)]}).status_code == 403
    # Un étudiant d'un autre semestre ne voit ni la SAÉ ni ses équipes, et ne peut pas en créer.
    client.force_login(promo.chloe.student)
    assert client.get(f"{URL}overview/", {"situation": str(s.pk)}).status_code == 404
    assert client.get(URL, {"situation": str(s.pk)}).json() == []
    assert post(client, "", {"situation": str(s.pk), "name": "C"}).status_code in (400, 403)
    assert Team.objects.count() == 1
    # Un enseignant du département voit les équipes, sans les gérer ni voir les étudiants sans équipe.
    teacher = promo.staff(Role.PAE_REFERENT)
    client.force_login(teacher)
    overview = client.get(f"{URL}overview/", {"situation": str(s.pk)}).json()
    assert (overview["can_manage"], overview["can_create"], len(overview["teams"]), overview["unassigned"]) == (
        False,
        False,
        1,
        [],
    )
    assert client.get(f"{URL}overview/", {"situation": "nope"}).status_code == 404
    assert client.get(URL, {"situation": "nope"}).json() == []
    assert client.get(f"{URL}overview/", {"situation": str(personal(promo.alice).pk)}).status_code == 404
