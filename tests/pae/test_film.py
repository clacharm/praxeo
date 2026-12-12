"""Film de la progression : une image par évaluation publiée, l'état des AC selon la règle du PAÉ, la grille de chacune."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from apps.authz.roles import Role, ScopeType
from apps.grids.content import clean_content
from apps.grids.models import Grid, GridVersion
from apps.pae.models import Assessment, CriterionAssessment, OutcomeAssessment, RegressionDecision
from apps.situations.models import Situation
from tests.pae.world import World

pytestmark = [pytest.mark.django_db, pytest.mark.api]

URL = "/api/v1/assessments/film/"
PARIS = ZoneInfo("Europe/Paris")


def version(world: World, number: int, criteria: list[dict], observables=()) -> GridVersion:
    grid = Grid.objects.get_or_create(department=world.promo.geii, situation=world.sae, title="Grille SAÉ 1.01")[0]
    content = clean_content({"criteria": criteria, "observables": list(observables)})
    return GridVersion.objects.create(
        grid=grid, number=number, content=content, published_at=datetime(2026, 9, 1, tzinfo=PARIS)
    )


def assessment(world: World, lead, grid_version, published: datetime | None, lines, criteria=()) -> Assessment:
    a = Assessment.objects.create(
        student=world.alice,
        situation=world.sae,
        created_by=lead,
        grid_version=grid_version,
        published_at=published,
        published_by=lead if published else None,
        comment="Oral du jour.",
    )
    a.assessors.set([lead])
    for outcome, level, extra in lines:
        OutcomeAssessment.objects.create(assessment=a, outcome=outcome, level=level, **extra)
    for key, extra in criteria:
        CriterionAssessment.objects.create(assessment=a, criterion=key, **extra)
    return a


@pytest.fixture
def lead(world: World):
    return world.promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, world.sae.pk)


@pytest.fixture
def film(world: World, lead):
    v1 = version(
        world,
        1,
        [
            {"key": "result", "label": "Résultat"},
            {"key": "demo", "label": "Démonstration", "mode": "binary", "block": "specific"},
        ],
        [{"outcome": world.a1.code, "criteria": [{"key": "capteur", "label": "Capteur étalonné", "mode": "binary"}]}],
    )
    v2 = version(world, 2, [{"key": "result", "label": "Résultat livré"}])
    first = assessment(
        world,
        lead,
        v1,
        datetime(2026, 9, 20, 10, tzinfo=PARIS),
        [
            (
                world.a1,
                "acquired",
                {"observations": [{"key": "capteur", "level": "", "observed": False, "value": None}]},
            ),
            (world.a2, "in_progress", {}),
        ],
        [("demo", {"observed": True}), ("result", {"level": "acquired"}), ("legacy", {"level": "nacq"})],
    )
    second = assessment(
        world,
        lead,
        v2,
        datetime(2026, 10, 20, 10, tzinfo=PARIS),
        [
            (
                world.a1,
                "in_progress",
                {
                    "regression": True,
                    "regression_from": "acquired",
                    "regression_decision": RegressionDecision.OVERRULED,
                },
            ),
            (world.a2, "acquired", {}),
        ],
    )
    assessment(world, lead, v2, None, [(world.a2, "nacq", {})])  # brouillon : hors du film
    return first, second


def test_le_film_de_l_etudiant(client, world, film):
    first, second = film
    client.force_login(world.alice)
    body = client.get(URL).json()
    assert [o["code"] for o in body["outcomes"]] == ["AC11.01", "AC11.02"]
    assert body["outcomes"][0]["competence"] == "Concevoir"
    one, two = body["frames"]
    assert (one["assessment"], two["assessment"]) == (str(first.pk), str(second.pk))
    assert (one["grid_version"]["number"], one["grid_changed"], two["grid_changed"]) == (1, False, True)
    assert [(c["outcome"], c["previous"], c["level"], c["counted"]) for c in one["changes"]] == [
        ("AC11.01", "", "acquired", True),
        ("AC11.02", "", "in_progress", True),
    ]
    assert one["changes"][0]["observations"] == [
        {
            "key": "capteur",
            "label": "Capteur étalonné",
            "mode": "binary",
            "block": "",
            "scale": None,
            "level": "",
            "observed": False,
            "value": None,
        }
    ]
    # Les critères, dans l'ordre de la grille ; un critère absent de la version garde sa clé.
    assert [(c["key"], c["label"], c["level"], c["observed"]) for c in one["criteria"]] == [
        ("result", "Résultat", "acquired", None),
        ("demo", "Démonstration", "", True),
        ("legacy", "legacy", "nacq", None),
    ]
    # Régression annulée : le niveau validé reste dans l'état.
    assert [(c["outcome"], c["previous"], c["counted"], c["regression_decision"]) for c in two["changes"]] == [
        ("AC11.01", "acquired", False, "overruled"),
        ("AC11.02", "in_progress", True, ""),
    ]
    assert two["state"] == [{"outcome": "AC11.01", "level": "acquired"}, {"outcome": "AC11.02", "level": "acquired"}]
    assert (two["situation"]["title"], two["assessors"][0]["last_name"], two["comment"]) == (
        world.sae.title,
        second.assessors.first().last_name,
        "Oral du jour.",
    )


@pytest.mark.security
def test_qui_voit_quel_film(client, world, film, lead):
    # L'équipe de la SAÉ voit le film de l'étudiant ; l'équipe d'une SAÉ dont elle n'est pas le public, rien.
    client.force_login(lead)
    assert len(client.get(URL, {"student": str(world.alice.uuid)}).json()["frames"]) == 2
    assert client.get(URL).json() == {"outcomes": [], "frames": []}  # pas évalué lui-même
    elsewhere = Situation.objects.create(
        department=world.promo.geii, kind="sae", origin="institutional", semester=world.promo.s3, title="SAÉ 3.01"
    )
    other = world.promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, elsewhere.pk)
    client.force_login(other)
    assert client.get(URL, {"student": str(world.alice.uuid)}).json()["frames"] == []
    # Un étudiant ne voit pas le film d'un autre.
    client.force_login(world.promo.bruno.student)
    assert client.get(URL, {"student": str(world.alice.uuid)}).json()["frames"] == []
    assert client.get(URL, {"student": "pas-un-uuid"}).status_code == 404
