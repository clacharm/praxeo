"""API du référentiel : lecture seule, pour tout utilisateur connecté."""

from __future__ import annotations

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests.factories import StudentFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]


@pytest.mark.security
def test_anonyme_401(client, geii):
    assert client.get("/api/v1/programmes/").status_code == 401
    assert client.get(f"/api/v1/programmes/{geii.uuid}/").status_code == 401


def test_liste(client, geii):
    client.force_login(StudentFactory.create())
    data = client.get("/api/v1/programmes/").json()
    assert data["count"] == 1
    assert data["results"][0] == {
        "uuid": str(geii.uuid),
        "code": "GEII",
        "name": "Génie électrique et informatique industrielle",
        "version": "PN 2027",
        "status": "draft",
    }


def test_detail_imbrique(client, geii):
    client.force_login(UserFactory.create())
    with CaptureQueriesContext(connection) as queries:
        data = client.get(f"/api/v1/programmes/{geii.uuid}/").json()
    assert len(queries) < 15  # préchargement : pas de requête par AC
    assert [t["code"] for t in data["tracks"]] == ["ARI", "EGE", "ESE"]
    by_name = {c["short_name"]: c for c in data["competences"]}
    assert by_name["Implanter"]["track"] == "ESE"
    assert by_name["Concevoir"]["track"] is None
    assert by_name["Concevoir"]["source"] == "pn2027"
    assert by_name["Concevoir"]["professional_situations"] == []
    assert data["can_edit"] is False
    concevoir_n1 = by_name["Concevoir"]["levels"][0]
    assert concevoir_n1["number"] == 1
    assert [o["code"] for o in concevoir_n1["outcomes"]] == ["AC11.01", "AC11.02", "AC11.03"]
    ce = by_name["Vérifier"]["components"][0]
    assert ce.pop("id") > 0
    assert ce == {
        "code": "CE2.01",
        "text": "En tenant compte des spécificités matérielles, réglementaires et contextuelles",
        "source": "pn2022",
    }


@pytest.mark.security
def test_programme_en_lecture_seule(client, geii):
    client.force_login(UserFactory.create(is_staff=True))
    assert client.post("/api/v1/programmes/", {}, content_type="application/json").status_code == 405
    assert client.delete(f"/api/v1/programmes/{geii.uuid}/").status_code == 405
