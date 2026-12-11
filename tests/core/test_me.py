"""``GET /api/v1/me``."""

from __future__ import annotations

import pytest
from django.test import Client

from tests.factories import EnrollmentFactory, StudentFactory, TrackFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]


@pytest.mark.security
def test_me_anonyme_401(client):
    assert client.get("/api/v1/me").status_code == 401


def test_me_personnel(client):
    agent = UserFactory.create(username="jdupont", first_name="Jean", last_name="Dupont")
    client.force_login(agent)
    data = client.get("/api/v1/me").json()
    assert data["username"] == "jdupont"
    assert data["is_student"] is False
    assert data["uuid"] == str(agent.uuid)
    assert data["departments"] == []
    assert data["roles"] == []
    assert data["dev_login"] is False
    assert data["tracks"] == []


def test_me_parcours_de_l_etudiant(client):
    enrollment = EnrollmentFactory.create()
    enrollment.track = TrackFactory.create(programme=enrollment.semester.programme, code="ESE")
    enrollment.save()
    old = EnrollmentFactory.create(student=enrollment.student, status="archived")  # archivée : ignorée
    old.track = TrackFactory.create(programme=old.semester.programme, code="EGE")
    old.save()
    client.force_login(enrollment.student)
    assert client.get("/api/v1/me").json()["tracks"] == ["ESE"]


@pytest.mark.security
def test_me_ne_renvoie_pas_le_nip(client):
    student = StudentFactory.create(student_number="99424242")
    client.force_login(student)
    response = client.get("/api/v1/me")
    assert response.json()["is_student"] is True
    assert "student_number" not in response.json()
    # Le NIP peut figurer dans l'identifiant CAS (p + NIP), mais dans aucun autre champ.
    assert {k for k, v in response.json().items() if "99424242" in str(v)} == {"username"}


@pytest.mark.security
def test_api_exige_csrf():
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(UserFactory.create())
    response = csrf_client.post("/api/v1/me", {})
    assert response.status_code == 403
    assert "CSRF" in response.json()["detail"]


@pytest.mark.unit
def test_departement_affiche_son_code():
    from tests.factories import DepartmentFactory

    assert str(DepartmentFactory.create(code="GEII")) == "GEII"


@pytest.mark.security
def test_me_liste_les_roles(client):
    import datetime

    from apps.authz.roles import Role
    from tests.factories import DepartmentFactory, RoleAssignmentFactory

    geii = DepartmentFactory.create(code="GEII", name="Génie électrique")
    user = UserFactory.create()
    RoleAssignmentFactory.create(user=user, department=geii, role=Role.DIRECTOR)
    RoleAssignmentFactory.create(user=user, department=geii, role=Role.PPP_TEACHER)
    RoleAssignmentFactory.create(
        user=user, role=Role.PAE_REFERENT, valid_to=datetime.date(2000, 1, 1)
    )  # expiré : ni rôle ni département
    client.force_login(user)
    data = client.get("/api/v1/me").json()
    assert [r["role"] for r in data["roles"]] == ["director", "ppp_teacher"]
    assert data["roles"][0] == {"role": "director", "department": "GEII", "scope_type": "", "scope_id": None}
    assert data["departments"] == [{"uuid": str(geii.uuid), "code": "GEII", "name": "Génie électrique"}]
