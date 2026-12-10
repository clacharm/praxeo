"""Tests de la santé de l'API et du refus par défaut."""

from __future__ import annotations

import pytest

pytestmark = [pytest.mark.django_db, pytest.mark.api]


def test_sante_repond_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_sante_accessible_sans_connexion(client):
    assert client.get("/api/v1/health").status_code == 200


@pytest.mark.security
@pytest.mark.urls("tests.urls_probe")
def test_api_refuse_anonyme_par_defaut(client):
    response = client.get("/probe/")
    assert response.status_code == 401
    assert response["WWW-Authenticate"].startswith("Session")


@pytest.mark.security
@pytest.mark.urls("tests.urls_probe")
def test_api_connecte_sans_droit_refuse_403(client, django_user_model):
    from rest_framework.permissions import IsAdminUser

    from tests.urls_probe import ProbeView

    user = django_user_model.objects.create_user(username="enseignant", password="x")
    client.force_login(user)
    ProbeView.permission_classes = [IsAdminUser]
    try:
        assert client.get("/probe/").status_code == 403
    finally:
        del ProbeView.permission_classes


@pytest.mark.security
def test_schema_refuse_anonyme(client):
    assert client.get("/api/schema/").status_code == 401


def test_schema_openapi_genere(admin_client):
    response = admin_client.get("/api/schema/")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    assert "openapi:" in response.content.decode()
    assert "/api/v1/health" in response.content.decode()


def test_sante_signale_base_injoignable(client, monkeypatch):
    from django.db.utils import OperationalError

    from apps.core import views

    class BrokenCursor:
        def __enter__(self):
            raise OperationalError("base injoignable")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(views.connection, "cursor", lambda: BrokenCursor())
    response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "error"}
    assert "injoignable" not in response.content.decode()
