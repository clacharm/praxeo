"""API des connecteurs : le directeur des études voit et lance ; les autres ne voient rien."""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.authz.roles import Role
from apps.integrations.models import Connector, SyncRun
from apps.integrations.scodoc.sync import start_run
from apps.integrations.tasks import run_sync
from tests.factories import DepartmentFactory, RoleAssignmentFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]


def director(department):
    return RoleAssignmentFactory(role=Role.DIRECTOR, department=department).user


def test_liste_et_detail(client, connector, monkeypatch):
    client.force_login(director(connector.department))
    data = client.get("/api/v1/connectors/").json()
    assert len(data) == 1
    item = data[0]
    assert item["department"] == "GEII" and item["remote_department"] == "GEII"
    assert item["credentials_present"] is False  # variables absentes hors de la fixture scodoc
    assert item["last_run"] is None and item["can_sync"] is True
    assert "secret_ref" not in item and "track_map" not in item


@pytest.mark.security
def test_hors_role_ou_hors_departement(client, connector):
    teacher = RoleAssignmentFactory(role=Role.PAE_REFERENT, department=connector.department).user
    client.force_login(teacher)
    assert client.get("/api/v1/connectors/").json() == []
    assert client.post(f"/api/v1/connectors/{connector.uuid}/sync/").status_code == 404
    other = director(DepartmentFactory(code="MMI"))
    client.force_login(other)
    assert client.get(f"/api/v1/connectors/{connector.uuid}/").status_code == 404
    assert client.get("/api/v1/sync-runs/").json()["count"] == 0
    client.logout()
    assert client.post(f"/api/v1/connectors/{connector.uuid}/sync/").status_code == 401


def test_lancer_une_synchronisation(client, scodoc, connector, django_capture_on_commit_callbacks):
    user = director(connector.department)
    client.force_login(user)
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            f"/api/v1/connectors/{connector.uuid}/sync/", {"dry_run": True}, content_type="application/json"
        )
    assert response.status_code == 202
    assert response.json()["status"] == "running" and response.json()["report"] is None
    run = SyncRun.objects.get()
    assert run.status == SyncRun.Status.SUCCESS and run.dry_run and run.triggered_by == user

    item = client.get(f"/api/v1/connectors/{connector.uuid}/").json()
    assert item["credentials_present"] is True
    assert item["last_run"]["report"]["students_created"] == 5
    assert item["last_run"]["triggered_by"] == user.get_full_name()
    runs = client.get("/api/v1/sync-runs/", {"connector": str(connector.uuid)}).json()
    assert runs["count"] == 1
    assert client.get("/api/v1/sync-runs/", {"connector": "pas-un-uuid"}).json()["count"] == 0


def test_refus_en_cours_ou_desactive(client, connector):
    client.force_login(director(connector.department))
    start_run(connector)
    assert client.post(f"/api/v1/connectors/{connector.uuid}/sync/").status_code == 409
    Connector.objects.filter(pk=connector.pk).update(enabled=False)
    response = client.post(f"/api/v1/connectors/{connector.uuid}/sync/")
    assert response.status_code == 400
    assert client.get(f"/api/v1/connectors/{connector.uuid}/").json()["can_sync"] is False


def test_tache_ignore_une_synchronisation_terminee(scodoc, connector):
    run = start_run(connector)
    assert run_sync.call(str(run.uuid)) == "success"
    assert run_sync.call(str(run.uuid)) == "success"  # déjà terminée : rien n'est relancé
    assert scodoc.tokens == 1


def test_commande(scodoc, connector, capsys):
    call_command("sync_scodoc", "--departement", "GEII", "--simulation")
    out = capsys.readouterr().out
    assert out.startswith("Simulation (rien n'est écrit) : 3 formsemestre(s), 6 étudiant(s).")
    assert "Écarté : Sansnip Camille (NIP invalide (4 à 20 chiffres))" in out
    call_command("sync_scodoc", "--departement", "GEII")
    assert SyncRun.objects.filter(dry_run=False, status=SyncRun.Status.SUCCESS).exists()


def test_commande_avertissements_et_echecs(scodoc, connector, capsys, monkeypatch):
    scodoc.students[101] = []
    call_command("sync_scodoc", "--departement", "GEII")
    assert "Attention : « BUT GEII semestre 1 » : aucun inscrit renvoyé" in capsys.readouterr().out
    with pytest.raises(CommandError, match="Aucun connecteur ScoDoc actif pour MMI"):
        call_command("sync_scodoc", "--departement", "MMI")
    start_run(connector)
    with pytest.raises(CommandError, match="déjà en cours"):
        call_command("sync_scodoc", "--departement", "GEII")
    SyncRun.objects.update(status=SyncRun.Status.FAILED)
    monkeypatch.delenv("SCODOC_TEST_USERNAME")
    with pytest.raises(CommandError, match="Échec : Identifiants absents"):
        call_command("sync_scodoc", "--departement", "GEII")


@pytest.mark.unit
def test_validations_du_connecteur(connector):
    from django.core.exceptions import ValidationError

    connector.secret_ref = "scodoc-geii"
    connector.track_map = {"AII": 3}
    with pytest.raises(ValidationError) as exc:
        connector.full_clean()
    assert set(exc.value.message_dict) == {"secret_ref", "track_map"}
    connector.secret_ref, connector.track_map = "SCODOC_GEII", {"AII": "ARI"}
    connector.full_clean()
    assert str(connector) == "ScoDoc 9 · GEII"
    assert "GEII" in str(start_run(connector))
