"""Réordonner les cartes du Kanban : poser une carte à un rang, dans sa colonne ou dans une autre."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.authz.roles import Role, ScopeType
from apps.logbook.models import Task
from tests.situations.test_situations import sae

pytestmark = [pytest.mark.django_db, pytest.mark.api]

URL = "/api/v1/tasks/"


def move(client, task: Task, status: str, position: int):
    return client.post(
        f"{URL}{task.pk}/move/", {"status": status, "position": position}, content_type="application/json"
    )


def titles(student, situation, status: str) -> list[str]:
    return list(
        Task.objects.filter(owner=student, situation=situation, status=status)
        .order_by("order")
        .values_list("title", flat=True)
    )


@pytest.fixture
def board(promo):
    s = sae(promo)
    alice = promo.alice.student
    tasks = {
        title: Task.objects.create(situation=s, owner=alice, title=title, status=status, order=order)
        for title, status, order in [
            ("A", "todo", 0),
            ("B", "todo", 1),
            ("C", "todo", 2),
            ("D", "doing", 5),
            ("E", "doing", 9),
        ]
    }
    Task.objects.filter(pk=tasks["D"].pk).update(started_on=timezone.localdate())
    Task.objects.filter(pk=tasks["E"].pk).update(started_on=timezone.localdate())
    Task.objects.create(situation=s, owner=promo.bruno.student, title="Bruno", status="todo", order=0)
    return s, tasks


def test_reordonner_dans_la_colonne(client, promo, board):
    s, tasks = board
    client.force_login(promo.alice.student)
    response = move(client, tasks["C"], "todo", 0)
    assert response.status_code == 200, response.content
    assert [(t["title"], t["order"]) for t in response.json()] == [("C", 0), ("A", 1), ("B", 2)]
    assert move(client, tasks["C"], "todo", 99).status_code == 200  # rang borné : en bas
    assert titles(promo.alice.student, s, "todo") == ["A", "B", "C"]
    assert titles(promo.bruno.student, s, "todo") == ["Bruno"]  # le tableau d'un autre ne bouge pas


def test_changer_de_colonne_a_un_rang(client, promo, board):
    s, tasks = board
    client.force_login(promo.alice.student)
    body = move(client, tasks["A"], "doing", 1).json()
    assert [(t["title"], t["order"]) for t in body] == [("D", 0), ("A", 1), ("E", 2)]
    assert body[1]["started_on"] == timezone.localdate().isoformat()  # dates réelles comme d'habitude
    assert titles(promo.alice.student, s, "todo") == ["B", "C"]
    # Une règle des dates réelles refuse le déplacement (fin avant le début) : rien ne bouge.
    Task.objects.filter(pk=tasks["E"].pk).update(started_on=timezone.localdate() + timedelta(days=3))
    tasks["E"].refresh_from_db()
    assert move(client, tasks["E"], "done", 0).status_code == 400
    assert titles(promo.alice.student, s, "doing") == ["D", "A", "E"]
    assert titles(promo.alice.student, s, "done") == []
    assert move(client, tasks["B"], "nope", 0).status_code == 400
    assert move(client, tasks["B"], "todo", -1).status_code == 400


@pytest.mark.security
def test_seul_l_etudiant_deplace_ses_cartes(client, promo, board):
    s, tasks = board
    client.force_login(promo.bruno.student)
    assert move(client, tasks["A"], "todo", 2).status_code == 404  # carnet d'un autre : invisible
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    client.force_login(lead)
    assert move(client, tasks["A"], "todo", 2).status_code == 403  # l'équipe lit le carnet, sans le modifier
    assert titles(promo.alice.student, s, "todo") == ["A", "B", "C"]
