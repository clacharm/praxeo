"""Circuit d'une preuve : soumise, validée ou à retravailler, soumise à nouveau ; historique et droits."""

from __future__ import annotations

import pytest

from apps.authz.roles import Role, ScopeType
from apps.organization.models import FollowedGroup
from apps.pae.models import Proof, ProofEvent
from apps.situations.models import Situation
from apps.traces.models import Trace
from tests.pae.world import ANALYSIS, World, portfolio, proof

pytestmark = [pytest.mark.django_db]

PROOFS = "/api/v1/proofs/"


def complete(world: World) -> Proof:
    return proof(world, outcomes=[world.a1], analysis=ANALYSIS)


def post(client, p: Proof, step: str, **data):
    return client.post(f"{PROOFS}{p.pk}/{step}/", data, content_type="application/json")


def teacher(world: World, situation: Situation | None = None):
    return world.promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, (situation or world.sae).pk)


@pytest.mark.api
def test_circuit_complet(client, world):
    p = proof(world, outcomes=[world.a1])
    tp = teacher(world)
    client.force_login(world.alice)
    url = f"{PROOFS}{p.pk}/"
    body = client.get(url).json()
    assert (body["state"], body["can_submit"], body["can_delete"], body["events"]) == ("draft", True, True, [])
    # Incomplète : on ne la soumet pas.
    response = post(client, p, "submit")
    assert response.status_code == 400 and "Complétez" in response.json()[0]
    client.patch(url, {"analysis": ANALYSIS}, content_type="application/json")
    body = post(client, p, "submit").json()
    assert (body["state"], body["can_edit"], body["can_submit"], body["can_withdraw"]) == (
        "submitted",
        False,
        False,
        True,
    )
    assert body["can_delete"] is False and body["state_changed_at"]
    # Figée pendant l'examen, et plus jamais supprimable.
    assert client.patch(url, {"title": "Autre"}, content_type="application/json").status_code == 403
    assert client.delete(url).status_code == 403
    assert post(client, p, "submit").status_code == 400

    client.force_login(tp)
    assert client.get(url).json()["can_review"] is True
    response = post(client, p, "review", decision="rework", comment="  ")
    assert response.status_code == 400 and "comment" in response.json()
    body = post(client, p, "review", decision="rework", comment="Ajoute la courbe mesurée.").json()
    assert (body["state"], body["can_review"]) == ("rework", False)
    assert body["events"][-1]["comment"] == "Ajoute la courbe mesurée."
    assert body["events"][-1]["actor"]["uuid"] == str(tp.uuid)

    client.force_login(world.alice)
    assert client.patch(url, {"title": "Prototype mesuré"}, content_type="application/json").status_code == 200
    assert post(client, p, "submit").json()["state"] == "submitted"

    client.force_login(tp)
    body = post(client, p, "review", decision="validated").json()
    assert body["state"] == "validated"
    assert client.get(f"/api/v1/portfolios/{p.portfolio_id}/").json()["validated_count"] == 1
    assert post(client, p, "review", decision="rework", comment="non").status_code == 400

    history = client.get(f"{url}history/").json()
    assert [e["kind"] for e in history] == ["submitted", "rework", "submitted", "validated"]
    first, second = history[0]["snapshot"], history[2]["snapshot"]
    assert (first["title"], second["title"]) == ("Prototype", "Prototype mesuré")
    assert first["outcomes"] == [{"code": "AC11.01", "text": world.a1.text}]
    assert first["traces"][0]["title"] == "Prototype" and first["traces"][0]["contextualization"]["who"] == "seul"
    assert history[1]["snapshot"] is None
    p.refresh_from_db()
    assert str(ProofEvent.objects.last()) == f"{p} : Validée"


@pytest.mark.security
def test_qui_peut_valider(client, world):
    promo = world.promo
    p = complete(world)
    client.force_login(world.alice)
    post(client, p, "submit")
    other_sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s3, title="SAÉ 3.01"
    )
    # Voient la preuve soumise, sans pouvoir la valider.
    for user in (
        promo.staff(Role.DIRECTOR),
        promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk),
        teacher(world, other_sae),
    ):
        client.force_login(user)
        assert client.get(f"{PROOFS}{p.pk}/").json()["can_review"] is False
        assert post(client, p, "review", decision="validated").status_code == 403
        assert post(client, p, "withdraw").status_code == 403
        assert post(client, p, "submit").status_code == 403
    # L'étudiant ne valide pas sa propre preuve ; un autre étudiant ne la voit pas.
    client.force_login(world.alice)
    assert post(client, p, "review", decision="validated").status_code == 403
    client.force_login(promo.bruno.student)
    assert post(client, p, "submit").status_code == 404
    # Responsable de la SAÉ : il valide.
    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, world.sae.pk))
    assert post(client, p, "review", decision="validated").json()["state"] == "validated"


@pytest.mark.api
def test_retirer_sa_soumission(client, world):
    p = complete(world)
    client.force_login(world.alice)
    assert post(client, p, "withdraw").status_code == 400  # brouillon : rien à retirer
    post(client, p, "submit")
    body = post(client, p, "withdraw").json()
    assert (body["state"], body["can_edit"]) == ("draft", True)
    assert [e["kind"] for e in body["events"]] == ["submitted", "withdrawn"]
    assert body["can_delete"] is False  # soumise une fois : l'historique reste
    client.force_login(teacher(world))
    assert post(client, p, "review", decision="validated").status_code == 400


@pytest.mark.security
def test_preuve_soumise_vue_du_departement(client, world):
    promo = world.promo
    p = complete(world)
    s3_sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s3, title="SAÉ 3.01"
    )
    colleague = teacher(world, s3_sae)  # du département, sans lien avec Alice
    foreign = promo.staff(Role.DIRECTOR, department=promo.other)

    def count(user) -> int:
        client.force_login(user)
        return int(client.get(PROOFS).json()["count"])

    assert (count(colleague), count(foreign)) == (0, 0)  # un brouillon reste privé
    client.force_login(world.alice)
    post(client, p, "submit")
    assert (count(colleague), count(foreign)) == (1, 0)
    client.force_login(world.alice)
    post(client, p, "withdraw")
    assert count(colleague) == 0


@pytest.mark.api
def test_filtres_de_l_examen(client, world):
    promo = world.promo
    submitted = complete(world)
    draft = complete(world)
    bruno_trace = Trace.objects.create(owner=promo.bruno.student, situation=world.sae, title="B", body="b")
    bruno = proof(world, trace=bruno_trace, portfolio=portfolio(world, student=promo.bruno.student))
    client.force_login(world.alice)
    post(client, submitted, "submit")
    tp = teacher(world)
    FollowedGroup.objects.create(teacher=tp, group=promo.td1)
    client.force_login(tp)

    def listed(query: str) -> set[str]:
        return {r["uuid"] for r in client.get(f"{PROOFS}?{query}").json()["results"]}

    assert listed("state=submitted") == {str(submitted.pk)}
    assert listed("state=draft") == {str(draft.pk), str(bruno.pk)}
    assert listed("state=inconnu") == {str(submitted.pk), str(draft.pk), str(bruno.pk)}
    assert listed("followed=true") == {str(submitted.pk), str(draft.pk)}  # TD1 : Alice, pas Bruno
    assert listed("reviewable=true&state=submitted") == {str(submitted.pk)}
    client.force_login(promo.staff(Role.DIRECTOR))
    assert listed("reviewable=true") == set()
