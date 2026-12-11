"""``/api/v1/me/groups`` : groupes suivis par l'enseignant, cochés par lui-même."""

from __future__ import annotations

import pytest

from apps.authz.roles import Role, ScopeType
from apps.organization.models import FollowedGroup
from tests.factories import GroupFactory, UserFactory

URL = "/api/v1/me/groups"

pytestmark = [pytest.mark.django_db, pytest.mark.api]


def put(client, groups):
    return client.put(URL, {"groups": [str(g.pk) for g in groups]}, content_type="application/json")


def test_cocher_puis_decocher_ses_groupes(client, promo):
    teacher = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, 1)
    client.force_login(teacher)
    assert client.get(URL).json() == []

    response = put(client, [promo.td1, promo.td2])
    assert response.status_code == 200, response.content
    rows = response.json()
    assert [r["name"] for r in rows] == ["TD1", "TD2"]
    assert rows[0]["semester"] == str(promo.s1.pk)
    assert rows[0]["semester_label"] == f"S1 · {promo.s1.academic_year.label} · GEII"

    put(client, [promo.td2])
    assert [r["name"] for r in client.get(URL).json()] == ["TD2"]
    assert FollowedGroup.objects.filter(teacher=teacher).count() == 1
    assert put(client, []).json() == []


@pytest.mark.security
def test_groupes_hors_de_ses_departements_refuses(client, promo):
    client.force_login(promo.staff(Role.PAE_REFERENT))
    foreign = GroupFactory.create(semester=promo.foreign.semester, name="TD9")
    response = put(client, [promo.td1, foreign])
    assert response.status_code == 400
    assert FollowedGroup.objects.count() == 0
    bad = client.put(URL, {"groups": ["pas-un-uuid"]}, content_type="application/json")
    assert bad.status_code == 400


@pytest.mark.security
def test_reserve_aux_enseignants(client, promo):
    client.force_login(promo.alice.student)
    assert client.get(URL).status_code == 403
    assert put(client, [promo.td1]).status_code == 403
    client.force_login(UserFactory.create())  # personnel sans rôle
    assert client.get(URL).status_code == 403
    client.logout()
    assert client.get(URL).status_code in (401, 403)


def test_chacun_ne_voit_que_les_siens(client, promo):
    a = promo.staff(Role.DIRECTOR)
    b = promo.staff(Role.PAE_REFERENT)
    FollowedGroup.objects.create(teacher=a, group=promo.td1)
    client.force_login(b)
    assert client.get(URL).json() == []
    assert str(FollowedGroup.objects.get()).startswith(a.get_full_name())
