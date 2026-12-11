"""Équipe enseignante d'une situation : l'architecte ajoute ses enseignants, qui évaluent et suivent."""

from __future__ import annotations

import pytest

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.situations.models import Situation
from tests.factories import UserFactory
from tests.situations.test_situations import personal, sae

pytestmark = [pytest.mark.django_db, pytest.mark.api]


def url(situation: Situation) -> str:
    return f"/api/v1/situations/{situation.pk}/teachers/"


def put(client, situation, users):
    return client.put(url(situation), {"teachers": [str(u.uuid) for u in users]}, content_type="application/json")


def test_l_architecte_compose_son_equipe(client, promo):
    s = sae(promo)
    architect = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    colleague = promo.staff(Role.PAE_REFERENT)
    other = promo.staff(Role.PPP_TEACHER)
    client.force_login(architect)
    data = client.get(url(s)).json()
    assert data["teachers"] == []
    assert {c["uuid"] for c in data["candidates"]} == {str(architect.uuid), str(colleague.uuid), str(other.uuid)}

    response = put(client, s, [colleague, other])
    assert response.status_code == 200, response.content
    assert {t["uuid"] for t in response.json()["teachers"]} == {str(colleague.uuid), str(other.uuid)}
    role = RoleAssignment.objects.get(user=colleague, role=Role.SITUATION_TEACHER)
    assert (role.scope_type, role.scope_id, role.department_id) == (ScopeType.SITUATION, s.pk, promo.geii.pk)

    put(client, s, [other])
    assert [t["uuid"] for t in client.get(url(s)).json()["teachers"]] == [str(other.uuid)]
    assert not RoleAssignment.objects.filter(user=colleague, role=Role.SITUATION_TEACHER).exists()


@pytest.mark.security
def test_seul_l_architecte_modifie_l_equipe(client, promo):
    s = sae(promo)
    colleague = promo.staff(Role.PAE_REFERENT)
    teacher = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, s.pk)
    client.force_login(teacher)
    data = client.get(url(s)).json()
    assert [t["uuid"] for t in data["teachers"]] == [str(teacher.uuid)]
    assert data["candidates"] == []  # l'enseignant ne compose pas l'équipe
    assert put(client, s, [colleague]).status_code == 403
    client.force_login(promo.alice.student)
    assert client.get(url(s)).status_code == 403

    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk))
    stranger = UserFactory.create()  # aucun rôle dans le département
    foreign = promo.staff(Role.PAE_REFERENT, department=promo.other)
    assert put(client, s, [stranger]).status_code == 400
    assert put(client, s, [foreign]).status_code == 400
    assert client.put(url(s), {"teachers": ["pas-un-uuid"]}, content_type="application/json").status_code == 400


@pytest.mark.security
def test_pas_d_equipe_pour_une_situation_personnelle(client, promo):
    club = personal(promo.alice)
    client.force_login(promo.alice.student)
    assert put(client, club, []).status_code == 403
    client.force_login(promo.staff(Role.DIRECTOR))
    assert client.get(url(club)).status_code == 403


def test_l_enseignant_liste_et_evalue(client, promo):
    s = sae(promo)
    teacher = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, s.pk)
    client.force_login(teacher)
    rows = client.get("/api/v1/assessments/roster/", {"situation": str(s.pk)}).json()
    assert len(rows) == 2  # Alice et Bruno, le semestre entier
    response = client.post(
        "/api/v1/assessments/",
        {"student": str(promo.alice.student.uuid), "situation": str(s.pk)},
        content_type="application/json",
    )
    assert response.status_code == 201, response.content
    # Il ouvre la fiche de ses étudiants (inscriptions), pas celle des autres semestres.
    seen = {r["student"]["uuid"] for r in client.get("/api/v1/enrollments/").json()["results"]}
    assert seen == {str(promo.alice.student.uuid), str(promo.bruno.student.uuid)}
    # Il ne peut pas reconfigurer la situation.
    patch = client.patch(f"/api/v1/situations/{s.pk}/", {"title": "x"}, content_type="application/json")
    assert patch.status_code == 403


def test_situations_suivies_par_un_etudiant(client, promo):
    s1 = sae(promo)
    td2_only = sae(promo, title="SAÉ 1.02")
    td2_only.audience_groups.set([promo.td2])
    sae(promo, semester=promo.s3, title="SAÉ 3.01")
    client.force_login(promo.staff(Role.DIRECTOR))

    def titles(student) -> list[str]:
        return sorted(
            r["title"] for r in client.get("/api/v1/situations/", {"audience_of": str(student)}).json()["results"]
        )

    assert titles(promo.alice.student.uuid) == [s1.title]
    assert titles(promo.bruno.student.uuid) == ["SAÉ 1.01", "SAÉ 1.02"]
    assert titles("00000000-0000-0000-0000-000000000000") == []
    assert titles("pas-un-uuid") == []


def test_predicat_equipe_sans_situation(promo):
    from django.contrib.auth.models import AnonymousUser

    from apps.situations.rules import teaches_situation

    teacher = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, sae(promo).pk)
    assert not teaches_situation(teacher, None)
    assert not teaches_situation(AnonymousUser(), sae(promo, title="SAÉ 1.02"))
