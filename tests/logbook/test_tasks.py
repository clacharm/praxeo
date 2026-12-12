"""Carnet de suivi : les tâches de l'étudiant dans une situation (Kanban et Gantt)."""

from __future__ import annotations

from datetime import timedelta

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

    today = timezone.localdate().isoformat()
    done = patch(client, task["uuid"], status="done", order=3).json()
    assert (done["status"], done["order"], done["started_on"], done["done_on"]) == ("done", 3, today, today)
    back = patch(client, task["uuid"], status="abandoned").json()
    assert (back["status"], back["started_on"], back["done_on"]) == ("abandoned", today, today)
    assert patch(client, task["uuid"], title="Capteur retenu").json()["done_on"] == today

    trace = Trace.objects.create(owner=promo.alice.student, situation=s, title="Comparatif", body="x")
    linked = patch(client, task["uuid"], traces=[str(trace.pk)]).json()
    assert [(t["uuid"], t["title"]) for t in linked["trace_details"]] == [(str(trace.pk), "Comparatif")]
    assert linked["trace_details"][0]["captured_at"].startswith(timezone.localdate().isoformat())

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


def test_dates_reelles_posees_au_changement_de_colonne(client, promo):
    s = sae(promo)
    client.force_login(promo.alice.student)
    today = timezone.localdate()
    day = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
    task = create(client, s).json()
    assert (task["started_on"], task["done_on"]) == (None, None)

    doing = patch(client, task["uuid"], status="doing").json()
    assert (doing["started_on"], doing["done_on"]) == (today.isoformat(), None)
    # L'étudiant corrige le début, puis la tâche est faite : le début corrigé reste.
    assert patch(client, task["uuid"], started_on=day(5)).json()["started_on"] == day(5)
    done = patch(client, task["uuid"], status="done").json()
    assert (done["started_on"], done["done_on"]) == (day(5), today.isoformat())
    # Corrigée en une fois : début et fin réels.
    fixed = patch(client, task["uuid"], started_on=day(9), done_on=day(7)).json()
    assert (fixed["started_on"], fixed["done_on"]) == (day(9), day(7))
    # Reprise : la fin s'efface, le début reste ; remise à faire : tout s'efface.
    again = patch(client, task["uuid"], status="doing").json()
    assert (again["started_on"], again["done_on"]) == (day(9), None)
    reset = patch(client, task["uuid"], status="todo").json()
    assert (reset["started_on"], reset["done_on"]) == (None, None)
    # Une piste abandonnée sans avoir commencé : seulement sa date d'abandon.
    dropped = patch(client, task["uuid"], status="abandoned").json()
    assert (dropped["started_on"], dropped["done_on"]) == (None, today.isoformat())
    # Faite d'emblée, avec ses dates.
    direct = create(client, s, status="done", started_on=day(3), done_on=day(1)).json()
    assert (direct["started_on"], direct["done_on"]) == (day(3), day(1))


def test_dates_reelles_coherentes(client, promo):
    s = sae(promo)
    client.force_login(promo.alice.student)
    today = timezone.localdate()
    tomorrow = (today + timedelta(days=1)).isoformat()
    todo = create(client, s).json()["uuid"]
    errors = patch(client, todo, started_on=today.isoformat()).json()
    assert errors == {"status": ["Une tâche à faire n'a pas encore de dates réelles."]}

    doing = patch(client, todo, status="doing").json()["uuid"]
    assert patch(client, doing, started_on=tomorrow).json() == {
        "started_on": ["Une date réelle ne peut pas être dans le futur."]
    }
    assert patch(client, doing, started_on=None).json() == {"started_on": ["Indiquez le début réel."]}
    assert patch(client, doing, done_on=today.isoformat()).json() == {
        "done_on": ["Une tâche en cours n'a pas encore de fin réelle."]
    }
    patch(client, doing, status="done")
    assert patch(client, doing, done_on=None).json() == {"done_on": ["Indiquez la fin réelle."]}
    yesterday = (today - timedelta(days=1)).isoformat()
    assert patch(client, doing, done_on=yesterday).json() == {
        "done_on": ["La fin réelle ne peut pas précéder le début réel."]
    }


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


@pytest.mark.api
def test_figer_le_planning_initial(client, promo):
    s = sae(promo)
    client.force_login(promo.alice.student)
    task = create(client, s).json()
    freeze = lambda: client.post(f"{URL}freeze/", {"situation": str(s.pk)}, content_type="application/json")  # noqa: E731
    response = freeze()
    assert response.status_code == 400 and "Planifiez au moins une tâche" in response.json()[0]

    patch(client, task["uuid"], planned_start="2026-10-01", planned_end="2026-10-08")
    unplanned = create(client, s, title="Sans dates").json()
    body = freeze().json()
    frozen = {t["title"]: (t["baseline_start"], t["baseline_end"], bool(t["baseline_frozen_at"])) for t in body}
    assert frozen == {"Choisir le capteur": ("2026-10-01", "2026-10-08", True), "Sans dates": (None, None, True)}
    assert "déjà figé" in freeze().json()[0]

    # Le planning initial ne bouge plus : on replanifie le prévu, et on ajoute une tâche en cours de route.
    moved = patch(client, task["uuid"], planned_end="2026-10-15", baseline_end="2026-10-15").json()
    assert (moved["planned_end"], moved["baseline_end"]) == ("2026-10-15", "2026-10-08")
    later = create(client, s, title="Imprévu", planned_start="2026-10-10").json()
    assert (later["baseline_start"], later["baseline_frozen_at"]) == (None, None)
    assert unplanned["uuid"]


@pytest.mark.security
def test_figer_reserve_a_l_etudiant_de_la_situation(client, promo):
    s = sae(promo)
    s3 = sae(promo, semester=promo.s3, title="SAÉ 3.01")
    client.force_login(promo.alice.student)
    create(client, s, planned_start="2026-10-01")
    other = Task.objects.get()

    def freeze(user, situation):
        client.force_login(user)
        return client.post(f"{URL}freeze/", {"situation": str(situation.pk)}, content_type="application/json")

    assert freeze(promo.alice.student, s3).status_code == 400  # pas de son public
    # Un enseignant ou un autre étudiant ne fige rien pour elle.
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    assert freeze(lead, s).status_code == 400
    assert freeze(promo.bruno.student, s).status_code == 400  # aucune tâche planifiée à lui
    other.refresh_from_db()
    assert other.baseline_frozen_at is None
