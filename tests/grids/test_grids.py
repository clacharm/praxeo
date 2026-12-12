"""Grilles d'évaluation : grille par défaut, versions (brouillon, publiée, nouvelle), dérivation, droits."""

from __future__ import annotations

import copy

import pytest

from apps.authz.roles import Role, ScopeType
from apps.grids.default import CONTENT
from apps.grids.models import Grid, GridVersion
from tests.factories import CompetenceFactory, LearningOutcomeFactory, LevelFactory
from tests.situations.test_situations import sae

pytestmark = [pytest.mark.django_db, pytest.mark.api]

GRIDS = "/api/v1/grids/"
VERSIONS = "/api/v1/grid-versions/"


def default_grid(client, user) -> dict:
    client.force_login(user)
    return next(g for g in client.get(GRIDS).json() if g["is_default"])


def post(client, url, data=None):
    return client.post(url, data or {}, content_type="application/json")


def patch(client, url, data):
    return client.patch(url, data, content_type="application/json")


def observable(code: str) -> dict:
    return {"outcome": code, "criteria": [{"key": "bilan", "label": "Bilan des puissances fait", "mode": "binary"}]}


def test_grille_par_defaut(client, promo):
    teacher = promo.staff(Role.PAE_REFERENT)
    grid = default_grid(client, teacher)
    assert (grid["title"], grid["author"], grid["can_edit"], grid["can_delete"]) == (
        "Grille multi-SAÉ",
        None,
        False,
        False,
    )
    [v1] = grid["versions"]
    assert (v1["number"], v1["published_at"] is not None, grid["current_version"], grid["draft_version"]) == (
        1,
        True,
        v1["uuid"],
        None,
    )
    version = client.get(f"{VERSIONS}{v1['uuid']}/").json()
    assert [c["key"] for c in version["content"]["criteria"]] == [
        "result",
        "approach",
        "justification",
        "critical_review",
        "adaptability",
    ]
    assert [d["label"] for d in version["content"]["dimensions"]] == [
        "Production",
        "Autonomie",
        "Explication",
        "Preuve",
    ]
    assert (version["previous"], version["can_edit"]) == (None, False)
    # Une seule grille par défaut, quelle que soit la fréquence des visites ; rien pour un étudiant.
    client.get(GRIDS)
    assert Grid.objects.filter(is_default=True).count() == 1
    client.force_login(promo.alice.student)
    assert client.get(GRIDS).json() == []
    # Un autre département a la sienne, invisible d'ici.
    other = default_grid(client, promo.staff(Role.DIRECTOR, department=promo.other))
    client.force_login(teacher)
    assert client.get(f"{GRIDS}{other['uuid']}/").status_code == 404


def test_cycle_des_versions(client, promo):
    level = LevelFactory.create(competence=CompetenceFactory.create(programme=promo.s1.programme))
    LearningOutcomeFactory.create(level=level, code="AC11.01")
    teacher = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, sae(promo).pk)
    source = default_grid(client, teacher)["current_version"]

    # Copier la grille par défaut : un brouillon de version 1, dont l'enseignante est l'autrice.
    body = post(
        client, GRIDS, {"department": str(promo.geii.pk), "title": "Grille du S1", "from_version": source}
    ).json()
    assert (body["author"]["uuid"], body["can_edit"], body["can_delete"]) == (str(teacher.uuid), True, True)
    assert body["derived_from"]["number"] == 1 and body["derived_from"]["title"] == "Grille multi-SAÉ"
    draft = body["draft_version"]
    url = f"{VERSIONS}{draft}/"
    version = client.get(url).json()
    assert version["note"] == "Dérivée de « Grille multi-SAÉ », version 1." and version["can_edit"] is True

    # Le brouillon se modifie ; un AC hors du référentiel du département est refusé.
    content = copy.deepcopy(version["content"])
    content["observables"] = [observable("AC99.99")]
    response = patch(client, url, {"content": content})
    assert response.status_code == 400 and "AC99.99" in str(response.json())
    content["observables"] = [observable("AC11.01")]
    content["criteria"] = content["criteria"][:3]
    saved = patch(client, url, {"content": content, "note": "Trois critères au S1."}).json()
    assert saved["content"]["observables"][0]["criteria"][0]["scale"] is None
    assert len(saved["content"]["criteria"]) == 3

    # Publier fige la version.
    published = post(client, f"{url}publish/").json()
    assert published["published_by"]["uuid"] == str(teacher.uuid) and published["can_edit"] is False
    assert patch(client, url, {"note": "après coup"}).status_code == 403
    assert post(client, f"{url}publish/").status_code == 403  # plus un brouillon
    assert client.delete(f"{GRIDS}{body['uuid']}/").status_code == 403  # publiée : la grille reste

    # Faire évoluer : un nouveau brouillon recopié ; un seul à la fois ; il s'abandonne.
    v2 = post(client, f"{GRIDS}{body['uuid']}/new-version/").json()
    assert (v2["number"], v2["previous"], len(v2["content"]["criteria"])) == (2, draft, 3)
    assert post(client, f"{GRIDS}{body['uuid']}/new-version/").status_code == 400
    assert client.delete(url).status_code == 403  # une version publiée ne se supprime pas
    assert client.delete(f"{VERSIONS}{v2['uuid']}/").status_code == 204
    history = client.get(f"{GRIDS}{body['uuid']}/").json()["versions"]
    assert [(v["number"], v["note"]) for v in history] == [(1, "Trois critères au S1.")]
    assert str(GridVersion.objects.get(pk=draft)) == "Grille du S1 — v1"


def test_qui_modifie(client, promo):
    author = promo.staff(Role.PAE_REFERENT)
    grid = post_grid(client, author, "Grille de Paul")
    other_teacher = promo.staff(Role.PPP_TEACHER)
    director = promo.staff(Role.DIRECTOR)
    url = f"{VERSIONS}{grid['draft_version']}/"

    client.force_login(other_teacher)
    detail = client.get(f"{GRIDS}{grid['uuid']}/").json()
    assert (detail["can_edit"], detail["can_delete"]) == (False, False)
    assert patch(client, url, {"note": "x"}).status_code == 403
    assert post(client, f"{url}publish/").status_code == 403
    assert patch(client, f"{GRIDS}{grid['uuid']}/", {"title": "Volée"}).status_code == 403

    # Le directeur modifie toutes les grilles, y compris la grille par défaut.
    client.force_login(director)
    assert (
        patch(client, f"{GRIDS}{grid['uuid']}/", {"title": "Grille revue", "department": str(promo.other.pk)}).json()[
            "title"
        ]
        == "Grille revue"
    )
    assert Grid.objects.get(pk=grid["uuid"]).department == promo.geii  # le département ne change pas
    default = default_grid(client, director)
    assert default["can_edit"] is True
    assert post(client, f"{GRIDS}{default['uuid']}/new-version/").status_code == 201
    client.force_login(other_teacher)
    assert post(client, f"{GRIDS}{default['uuid']}/new-version/").status_code == 403

    # Une grille jamais publiée se supprime, par son autrice.
    client.force_login(author)
    assert client.delete(f"{GRIDS}{grid['uuid']}/").status_code == 204
    assert client.delete(f"{VERSIONS}{default['draft_version'] or default['current_version']}/").status_code == 403


def post_grid(client, user, title, **extra):
    client.force_login(user)
    response = post(client, GRIDS, {"department": str(user.roles.first().department.pk), "title": title, **extra})
    assert response.status_code == 201, response.content
    return response.json()


@pytest.mark.security
def test_deriver_pour_une_sae(client, promo):
    s = sae(promo)
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s.pk)
    outsider = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, sae(promo, title="Autre").pk)
    source = default_grid(client, lead)["current_version"]

    client.force_login(outsider)
    response = post(client, GRIDS, {"situation": str(s.pk), "title": "Pas la mienne", "from_version": source})
    assert response.status_code == 403, response.content
    client.force_login(lead)
    body = post(client, GRIDS, {"situation": str(s.pk), "title": "Grille SAÉ 1.01", "from_version": source}).json()
    assert (body["situation_detail"]["title"], body["department"]) == ("SAÉ 1.01", str(promo.geii.pk))
    assert [g["title"] for g in client.get(GRIDS, {"situation": str(s.pk)}).json()] == ["Grille SAÉ 1.01"]
    assert [g["title"] for g in client.get(GRIDS, {"kind": "department"}).json()] == ["Grille multi-SAÉ"]
    assert client.get(GRIDS, {"department": str(promo.geii.pk), "kind": "situation"}).json()[0]["uuid"] == body["uuid"]
    assert client.get(GRIDS, {"situation": "pas-un-uuid"}).json() == []
    # Le directeur dérive pour toute SAÉ du département, sans en être l'équipe.
    director = promo.staff(Role.DIRECTOR)
    client.force_login(director)
    assert post(client, GRIDS, {"situation": str(s.pk), "title": "Par la direction"}).status_code == 201
    client.force_login(lead)

    # Sans département ni SAÉ ; d'une version qu'on ne voit pas ; d'un étudiant : refusé.
    assert post(client, GRIDS, {"title": "Où ?"}).status_code == 400
    foreign = default_grid(client, promo.staff(Role.DIRECTOR, department=promo.other))["current_version"]
    client.force_login(lead)
    response = post(client, GRIDS, {"department": str(promo.geii.pk), "title": "x", "from_version": foreign})
    assert response.status_code == 400 and "from_version" in response.json()
    client.force_login(promo.alice.student)
    assert post(client, GRIDS, {"department": str(promo.geii.pk), "title": "x"}).status_code == 403


def test_grille_vide_ne_se_publie_pas(client, promo):
    grid = post_grid(client, promo.staff(Role.DIRECTOR), "Vide")
    response = post(client, f"{VERSIONS}{grid['draft_version']}/publish/")
    assert response.status_code == 400 and "vide" in response.json()[0]


def test_default_content_is_valid():
    from apps.grids.content import clean_content

    assert clean_content(CONTENT) == CONTENT
