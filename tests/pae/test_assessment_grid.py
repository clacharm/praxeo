"""Évaluer avec une grille : grille en vigueur, version gardée, notation selon le mode, observables des AC."""

from __future__ import annotations

from typing import Any

import pytest
from django.utils import timezone

from apps.authz.roles import Role, ScopeType
from apps.grids.content import clean_content
from apps.grids.models import Grid, GridVersion
from apps.organization.models import Enrollment
from apps.pae.models import Assessment, CriterionAssessment
from tests.pae.world import World

pytestmark = [pytest.mark.django_db, pytest.mark.api]

URL = "/api/v1/assessments/"
IN_EFFECT = "/api/v1/grid-versions/in-effect/"

SAE_CONTENT: dict[str, Any] = {
    "criteria": [
        {"key": "result", "label": "Résultat"},
        {"key": "demo", "label": "Démonstration", "mode": "binary", "block": "specific"},
        {
            "key": "oral",
            "label": "Oral",
            "mode": "scale",
            "block": "specific",
            "scale": {"min": 0, "max": 20, "min_label": "Hésitant", "max_label": "Assuré"},
        },
    ],
    "observables": [
        {
            "outcome": "AC11.01",
            "criteria": [
                {"key": "capteur", "label": "Capteur étalonné", "mode": "binary"},
                {
                    "key": "precision",
                    "label": "Précision",
                    "mode": "scale",
                    "scale": {"max": 5, "min_label": "a", "max_label": "b"},
                },
                {"key": "schema", "label": "Schéma", "mode": "levels"},
            ],
        }
    ],
}


@pytest.fixture
def sae(world: World):
    world.sae.targeted_outcomes.set([world.a1, world.a2])
    return world.sae


@pytest.fixture
def lead(world: World, sae):
    return world.promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, sae.pk)


def sae_grid(world: World, sae, number: int = 1, grid: Grid | None = None, content=SAE_CONTENT) -> GridVersion:
    grid = grid or Grid.objects.create(department=world.promo.geii, situation=sae, title="Grille SAÉ 1.01")
    return GridVersion.objects.create(
        grid=grid, number=number, content=clean_content(content), published_at=timezone.now()
    )


def create(client, world: World, sae, student=None, **data):
    payload = {"student": str((student or world.alice).uuid), "situation": str(sae.pk), **data}
    return client.post(URL, payload, content_type="application/json")


def patch(client, uuid: str, **data):
    return client.patch(f"{URL}{uuid}/", data, content_type="application/json")


def test_grille_en_vigueur_et_version_gardee(client, world, sae, lead):
    client.force_login(lead)
    # Sans grille propre à la SAÉ : la grille par défaut du département.
    first = create(client, world, sae).json()
    assert (first["grid_version"]["title"], first["grid_version"]["number"]) == ("Grille multi-SAÉ", 1)
    assert client.get(IN_EFFECT, {"situation": str(sae.pk)}).json()["grid_title"] == "Grille multi-SAÉ"

    # Une grille publiée pour la SAÉ devient celle des nouvelles évaluations.
    v1 = sae_grid(world, sae)
    assert client.get(IN_EFFECT, {"situation": str(sae.pk)}).json()["uuid"] == str(v1.pk)
    second = create(client, world, sae, student=world.promo.bruno.student).json()
    assert second["grid_version"]["uuid"] == str(v1.pk)

    # Une nouvelle version ne change pas les évaluations commencées.
    v2 = sae_grid(world, sae, number=2, grid=v1.grid)
    assert client.get(IN_EFFECT, {"situation": str(sae.pk)}).json()["uuid"] == str(v2.pk)
    again = patch(client, second["uuid"], comment="relu", grid_version=str(v2.pk)).json()
    assert again["grid_version"]["uuid"] == str(v1.pk)
    assert patch(client, first["uuid"], comment="relu").json()["grid_version"]["number"] == 1


def test_notation_selon_le_mode(client, world, sae, lead):
    sae_grid(world, sae)
    client.force_login(lead)
    uuid = create(client, world, sae).json()["uuid"]
    criteria = [
        {"criterion": "result", "level": "acquired", "value": 3},
        {"criterion": "demo", "observed": True, "level": "acquired"},
        {"criterion": "oral", "value": 14, "comment": " posé "},
    ]
    saved = patch(client, uuid, criteria=criteria).json()["criteria"]
    assert [(c["criterion"], c["level"], c["observed"], c["value"], c["comment"]) for c in saved] == [
        ("result", "acquired", None, None, ""),
        ("demo", "", True, None, ""),
        ("oral", "", None, 14, "posé"),
    ]
    refused = {
        "inconnu": ({"criterion": "approach", "level": "acquired"}, "n'est pas dans la grille"),
        "niveau": ({"criterion": "result", "observed": True}, "quatre niveaux"),
        "observé": ({"criterion": "demo", "level": "acquired"}, "observé ou non"),
        "curseur": ({"criterion": "oral", "value": 21}, "de 0 à 20"),
    }
    for line, message in refused.values():
        response = patch(client, uuid, criteria=[line])
        assert response.status_code == 400 and message in response.json()["criteria"][0], response.content


def test_observables_des_ac(client, world, sae, lead):
    sae_grid(world, sae)
    client.force_login(lead)
    uuid = create(client, world, sae).json()["uuid"]

    def outcome(code_outcome, observations):
        return {"outcome": str(code_outcome.pk), "level": "in_progress", "observations": observations}

    observations = [
        {"key": "capteur", "observed": False},
        {"key": "precision", "value": 4},
        {"key": "schema", "level": "acquired", "observed": True},
    ]
    line = patch(client, uuid, outcomes=[outcome(world.a1, observations), outcome(world.a2, [])]).json()["outcomes"][0]
    # Les observables éclairent le niveau de l'AC sans le calculer : il reste celui choisi.
    assert line["level"] == "in_progress"
    assert line["observations"] == [
        {"key": "capteur", "level": "", "observed": False, "value": None},
        {"key": "precision", "level": "", "observed": None, "value": 4},
        {"key": "schema", "level": "acquired", "observed": None, "value": None},
    ]
    refused = [
        (outcome(world.a1, [{"key": "capteur", "observed": True}] * 2), "n'apparaît qu'une fois"),
        (outcome(world.a1, [{"key": "cablage", "observed": True}]), "n'est pas un observable"),
        (outcome(world.a2, [{"key": "capteur", "observed": True}]), "AC11.02 : « capteur »"),
        (outcome(world.a1, [{"key": "precision", "value": 6}]), "de 0 à 5"),
    ]
    for line_data, message in refused:
        response = patch(client, uuid, outcomes=[line_data])
        assert response.status_code == 400 and message in response.json()["outcomes"][0], response.content


@pytest.mark.security
def test_choisir_la_version(client, world, sae, lead):
    v1 = sae_grid(world, sae)
    client.force_login(world.promo.staff(Role.DIRECTOR, department=world.promo.other))
    foreign = client.get("/api/v1/grids/").json()[0]["current_version"]
    draft_version = GridVersion.objects.create(grid=v1.grid, number=2, content={})

    client.force_login(lead)
    response = create(client, world, sae, grid_version=foreign)
    assert response.status_code == 400 and "ne vaut pas" in response.json()["grid_version"][0]
    assert create(client, world, sae, grid_version=str(draft_version.pk)).status_code == 400
    default = client.get("/api/v1/grids/", {"kind": "department"}).json()[0]["current_version"]
    chosen = create(client, world, sae, grid_version=default).json()
    assert chosen["grid_version"]["uuid"] == default


def test_evaluation_ancienne_sans_grille(client, world, sae, lead):
    old = Assessment.objects.create(student=world.alice, situation=sae, created_by=lead)
    old.assessors.set([lead])
    v1 = sae_grid(world, sae)
    client.force_login(lead)
    assert patch(client, str(old.pk), comment="repris").json()["grid_version"]["uuid"] == str(v1.pk)


def test_sans_situation_grille_du_departement(client, world):
    competence_lead = world.promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk)
    client.force_login(competence_lead)
    response = client.post(URL, {"student": str(world.alice.uuid)}, content_type="application/json")
    assert response.status_code == 201, response.content
    assert response.json()["grid_version"]["title"] == "Grille multi-SAÉ"


@pytest.mark.security
def test_l_etudiant_lit_la_grille_de_sa_sae(client, world, sae, lead):
    v1 = sae_grid(world, sae)
    draft_version = GridVersion.objects.create(grid=v1.grid, number=2, content={})
    client.force_login(world.alice)
    body = client.get(IN_EFFECT, {"situation": str(sae.pk)}).json()
    assert (body["uuid"], body["can_edit"]) == (str(v1.pk), False)
    assert client.get(f"/api/v1/grid-versions/{draft_version.pk}/").status_code == 404
    assert client.get("/api/v1/grids/").json() == []  # la liste des grilles reste aux enseignants
    assert client.get(IN_EFFECT, {"situation": "pas-un-uuid"}).status_code == 404
    assert client.get(IN_EFFECT).status_code == 404

    # Ailleurs : ni la SAÉ, ni sa grille.
    client.force_login(world.promo.foreign.student)
    assert client.get(IN_EFFECT, {"situation": str(sae.pk)}).status_code == 404
    assert client.get(f"/api/v1/grid-versions/{v1.pk}/").status_code == 404

    # Une version d'une autre SAÉ, qu'il ne voit pas, n'est pas servie même si la SAÉ l'est.
    client.force_login(world.promo.chloe.student)
    assert client.get(f"/api/v1/grid-versions/{v1.pk}/").status_code == 404


@pytest.mark.security
def test_hors_des_enseignants_pas_de_grille(client, world, sae):
    """Un rôle sans enseignement (jury) voit la SAÉ, pas sa grille."""
    client.force_login(world.promo.staff(Role.JURY_MEMBER))
    assert client.get(f"/api/v1/situations/{sae.pk}/").status_code == 200
    assert client.get(IN_EFFECT, {"situation": str(sae.pk)}).status_code == 404


def test_etudiant_sans_inscription_et_libelles(client, world, sae):
    competence_lead = world.promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk)
    old = Assessment.objects.create(student=world.alice, created_by=competence_lead)
    old.assessors.set([competence_lead])
    world.promo.alice.status = Enrollment.Status.ARCHIVED
    world.promo.alice.save()
    client.force_login(competence_lead)
    response = patch(client, str(old.pk), comment="dossier clos")
    assert response.status_code == 200, response.content
    assert response.json()["grid_version"] is None

    observed = CriterionAssessment(assessment=old, criterion="demo", observed=False)
    scaled = CriterionAssessment(assessment=old, criterion="oral", value=12)
    assert (str(observed), str(scaled)) == ("demo : non observé", "oral : 12")
    assert str(CriterionAssessment(assessment=old, criterion="demo", observed=True)) == "demo : observé"
