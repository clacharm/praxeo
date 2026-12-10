"""Suite de M8 : choix des co-évaluateurs, et régressions tranchées par le responsable de la compétence."""

from __future__ import annotations

import pytest

from apps.authz.roles import Role, ScopeType
from apps.pae.models import OutcomeAssessment
from tests.factories import UserFactory
from tests.pae.test_assessments import axis, draft, line, publish
from tests.pae.world import portfolio

pytestmark = [pytest.mark.django_db]

ASSESSORS = "/api/v1/assessments/assessors/"
REGRESSIONS = "/api/v1/regressions/"


@pytest.fixture
def sae(world):
    world.sae.targeted_outcomes.set([world.a1, world.a2])
    return world.sae


@pytest.fixture
def lead(world, sae):
    return world.promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, sae.pk)


@pytest.fixture
def judge(world):
    """Responsable de la compétence « Concevoir » (AC a1, a2) dans le département d'Alice."""
    return world.promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk)


def regress(client, world, sae, lead) -> OutcomeAssessment:
    """AC11.01 validé, puis redescendu « en cours » avec confirmation."""
    client.force_login(lead)
    first = draft(client, world, sae, outcomes=[line(world.a1, "acquired")], axes=[axis("x", world.a1)]).json()
    assert publish(client, first["uuid"]).status_code == 200
    second = draft(
        client,
        world,
        sae,
        outcomes=[line(world.a1, "in_progress", "ne fonctionne plus")],
        axes=[axis("a", world.a1), axis("b", world.a1)],
    ).json()
    assert publish(client, second["uuid"], confirm=True).status_code == 200
    return OutcomeAssessment.objects.get(regression=True)


def decide(client, pk, decision: str, note: str = ""):
    return client.post(
        f"{REGRESSIONS}{pk}/decide/", {"decision": decision, "note": note}, content_type="application/json"
    )


# --- Co-évaluateurs ------------------------------------------------------------------------


@pytest.mark.api
def test_co_evaluateurs_possibles(client, world, lead):
    promo = world.promo
    colleague = promo.staff(Role.PAE_REFERENT)
    promo.staff(Role.DIRECTOR, department=promo.foreign.semester.department)  # autre département : absent
    UserFactory.create()  # sans rôle : absent
    client.force_login(lead)
    response = client.get(ASSESSORS, {"student": str(world.alice.uuid)})
    assert response.status_code == 200
    uuids = {u["uuid"] for u in response.json()}
    assert uuids == {str(lead.uuid), str(colleague.uuid)}


@pytest.mark.security
def test_co_evaluateurs_refuses(client, world, lead):
    client.force_login(lead)
    assert client.get(ASSESSORS, {"student": "pas-un-uuid"}).status_code == 404
    assert client.get(ASSESSORS, {"student": str(lead.uuid)}).status_code == 404  # pas un étudiant
    client.force_login(world.promo.staff(Role.DIRECTOR, department=world.promo.foreign.semester.department))
    assert client.get(ASSESSORS, {"student": str(world.alice.uuid)}).status_code == 403
    client.force_login(world.alice)
    assert client.get(ASSESSORS, {"student": str(world.alice.uuid)}).status_code == 403


# --- Régressions ---------------------------------------------------------------------------


@pytest.mark.api
def test_regression_signalee_puis_maintenue(client, world, sae, lead, judge):
    regression = regress(client, world, sae, lead)
    assert (regression.regression_from, regression.regression_decision) == ("acquired", "pending")

    client.force_login(judge)
    data = client.get(REGRESSIONS, {"pending": "true"}).json()
    assert data["count"] == 1
    row = data["results"][0]
    assert (row["outcome"]["code"], row["competence"], row["level"], row["regression_from"]) == (
        "AC11.01",
        "Concevoir",
        "in_progress",
        "acquired",
    )
    assert (row["comment"], row["situation"]["title"], row["can_decide"]) == ("ne fonctionne plus", "SAÉ 1.01", True)
    assert [a["uuid"] for a in row["assessors"]] == [str(lead.uuid)]

    response = decide(client, regression.pk, "upheld")
    assert response.status_code == 200, response.content
    body = response.json()
    assert (body["regression_decision"], body["decided_by"]["uuid"], body["can_decide"]) == (
        "upheld",
        str(judge.uuid),
        False,
    )
    assert client.get(REGRESSIONS, {"pending": "true"}).json()["count"] == 0
    assert client.get(REGRESSIONS, {"pending": "false"}).json()["count"] == 1
    # Une fois tranchée, plus de décision possible.
    assert decide(client, regression.pk, "overruled", "erreur").status_code == 403

    client.force_login(world.alice)
    a1 = next(
        o for o in client.get(f"/api/v1/portfolios/{portfolio(world).pk}/").json()["outcomes"] if o["code"] == "AC11.01"
    )
    assert (a1["current"]["level"], a1["current"]["regression_decision"]) == ("in_progress", "upheld")


@pytest.mark.api
def test_regression_annulee_retablit_le_niveau_valide(client, world, sae, lead, judge):
    regression = regress(client, world, sae, lead)
    client.force_login(judge)
    response = decide(client, regression.pk, "overruled")
    assert response.status_code == 400
    assert response.json() == {"note": ["Expliquez pourquoi la régression est annulée."]}
    assert decide(client, regression.pk, "pending", "x").status_code == 400  # pas une décision
    response = decide(client, regression.pk, "overruled", "Panne du banc, pas de l'étudiant.")
    assert response.status_code == 200
    assert response.json()["regression_note"] == "Panne du banc, pas de l'étudiant."

    client.force_login(world.alice)
    a1 = next(
        o for o in client.get(f"/api/v1/portfolios/{portfolio(world).pk}/").json()["outcomes"] if o["code"] == "AC11.01"
    )
    assert a1["current"]["level"] == "acquired"  # le niveau validé reste
    assert a1["axes"] == ["x"]
    # La ligne annulée reste lisible dans l'évaluation, avec la décision.
    lines = [o for a in client.get("/api/v1/assessments/").json()["results"] for o in a["outcomes"]]
    assert ("in_progress", "overruled") in [(o["level"], o["regression_decision"]) for o in lines]

    # Une nouvelle évaluation « en cours » est de nouveau une régression par rapport au niveau validé.
    client.force_login(lead)
    third = draft(
        client, world, sae, outcomes=[line(world.a1, "in_progress")], axes=[axis("a", world.a1), axis("b", world.a1)]
    ).json()
    assert publish(client, third["uuid"]).json()["code"] == "regression"


@pytest.mark.security
def test_qui_voit_et_tranche_les_regressions(client, world, sae, lead, judge):
    promo = world.promo
    regression = regress(client, world, sae, lead)
    director = promo.staff(Role.DIRECTOR)
    other_lead = promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.verify.pk)
    foreign_lead = promo.staff(
        Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk, department=promo.foreign.semester.department
    )
    # Le directeur voit, sans trancher.
    client.force_login(director)
    rows = client.get(REGRESSIONS).json()["results"]
    assert [(r["id"], r["can_decide"]) for r in rows] == [(regression.pk, False)]
    assert decide(client, regression.pk, "upheld").status_code == 403
    # Ni la situation, ni une autre compétence, ni un autre département, ni l'étudiante.
    for user in (lead, other_lead, foreign_lead, world.alice):
        client.force_login(user)
        assert client.get(REGRESSIONS).json()["count"] == 0
        assert decide(client, regression.pk, "upheld").status_code == 404
    client.force_login(judge)
    assert client.get(f"{REGRESSIONS}{regression.pk}/").json()["can_decide"] is True


@pytest.mark.unit
def test_decision_concurrente_refusee(client, world, sae, lead, judge):
    """Deux décisions sur la même régression : la seconde voit l'état verrouillé et échoue."""
    from rest_framework.exceptions import ValidationError

    from apps.pae.assessment import decide_regression

    regression = regress(client, world, sae, lead)
    decide_regression(regression, judge, "upheld", "")
    with pytest.raises(ValidationError):
        decide_regression(regression, judge, "overruled", "trop tard")
