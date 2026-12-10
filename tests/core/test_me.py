"""``GET /api/v1/me``."""

from __future__ import annotations

import pytest
from django.test import Client

from tests.factories import StudentFactory, UserFactory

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
