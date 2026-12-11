"""Carnet de suivi : les tâches de l'étudiant dans une situation (Kanban)."""

from __future__ import annotations

import pytest
from django.utils import timezone

from apps.authz.roles import Role, ScopeType
from apps.logbook.models import Task
from apps.traces.models import Trace
from tests.situations.test_situations import sae

pytestmark = [pytest.mark.django_db, pytest.mark.api]

URL = "/api/v1/tasks/"


def create(client, situation, **fields):
    return client.post(
        URL, {"situation": str(situation.pk), "title": "Choisir le capteur", **fields}, content_type="application/json"
    )


def patch(client, task_uuid, **fields):
    return client.patch(f"{URL}{task_uuid}/", fields, content_type="application/json")


def test_l_etudiant_tient_son_carnet(client, promo):
    s = sae(promo)
    client.force_login(promo.alice.student)
    response = create(client, s, planned_start="2026-10-01", planned_end="2026-10-15")
    assert response.status_code == 201, response.content
    task = response.json()
    assert (task["status"], task["owner"], task["done_on"], task["can_edit"]) == (
        "todo",
        str(promo.alice.student.uuid),
        None,
        True,
    )

    done = patch(client, task["uuid"], status="done", order=3).json()
    assert (done["status"], done["order"], done["done_on"]) == ("done", 3, timezone.localdate().isoformat())
    back = patch(client, task["uuid"], status="abandoned").json()
    assert (back["status"], back["done_on"]) == ("abandoned", None)
    assert patch(client, task["uuid"], title="Capteur retenu").json()["done_on"] is None

    trace = Trace.objects.create(owner=promo.alice.student, situation=s, title="Comparatif", body="x")
    linked = patch(client, task["uuid"], traces=[str(trace.pk)]).json()
    assert linked["trace_details"] == [{"uuid": str(trace.pk), "title": "Comparatif"}]

    assert client.delete(f"{URL}{task['uuid']}/").status_code == 204
    assert not Task.objects.exists()


def test_validations(client, promo):
    s = sae(promo)
    other = sae(promo, title="SAÉ 1.02")
    client.force_login(promo.alice.student)
    assert create(client, s, planned_start="2026-10-15", planned_end="2026-10-01").status_code == 400
    task = create(client, s).json()
    assert patch(client, task["uuid"], planned_start="2026-11-02", planned_end="2026-11-01").status_code == 400
    assert patch(client, task["uuid"], situation=str(other.pk)).status_code == 400
    foreign = Trace.objects.create(owner=promo.bruno.student, situation=s, title="Bruno", body="x")
    elsewhere = Trace.objects.create(owner=promo.alice.student, situation=other, title="Ailleurs", body="x")
    assert patch(client, task["uuid"], traces=[str(foreign.pk)]).status_code == 400
    assert patch(client, task["uuid"], traces=[str(elsewhere.pk)]).status_code == 400
    # Une SAÉ dont l'étudiante n'est pas du public.
    s3 = sae(promo, semester=promo.s3, title="SAÉ 3.01")
    assert create(client, s3).status_code == 400


@pytest.mark.security
def test_qui_voit_et_qui_ecrit(client, promo):
    s = sae(promo)
    client.force_login(promo.alice.student)
    task = create(client, s).json()

    def sees(user) -> bool:
        client.force_login(user)
        return [t["uuid"] for t in client.get(URL).json()] == [task["uuid"]]

    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    assert sees(lead)
    assert sees(promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, s.pk))
    assert sees(promo.staff(Role.DIRECTOR))
    assert sees(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk))
    assert not sees(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td2.pk))
    assert not sees(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, sae(promo, title="Autre").pk))
    assert not sees(promo.bruno.student)

    # L'équipe lit sans écrire ; un autre étudiant ne voit rien.
    client.force_login(lead)
    assert client.get(URL).json()[0]["can_edit"] is False
    assert patch(client, task["uuid"], status="done").status_code == 403
    assert create(client, s).status_code in (400, 403)
    client.force_login(promo.bruno.student)
    assert patch(client, task["uuid"], status="done").status_code == 404


def test_filtres(client, promo):
    s = sae(promo)
    other = sae(promo, title="SAÉ 1.02")
    client.force_login(promo.alice.student)
    create(client, s)
    create(client, other)
    assert len(client.get(URL, {"situation": str(s.pk)}).json()) == 1
    assert len(client.get(URL, {"student": str(promo.alice.student.uuid)}).json()) == 2
    assert client.get(URL, {"situation": "pas-un-uuid"}).json() == []
    assert str(Task.objects.first()) == "Choisir le capteur"
