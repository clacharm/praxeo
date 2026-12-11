"""Une trace reliée aux AC, CE et situations professionnelles dès le dépôt, puis reprise dans une preuve."""

from __future__ import annotations

import pytest

from apps.pae.models import Proof
from apps.referentials.models import EssentialComponent, LearningOutcome, ProfessionalSituation
from apps.traces.models import Trace
from tests.factories import LearningOutcomeFactory, ProgrammeFactory
from tests.pae.world import World, portfolio, proof

pytestmark = [pytest.mark.django_db, pytest.mark.api]

TRACES = "/api/v1/traces/"


def links(trace: Trace) -> tuple[set[str], set[str], set[str]]:
    return (
        set(trace.outcomes.values_list("code", flat=True)),
        set(trace.components.values_list("code", flat=True)),
        set(trace.professional_situations.values_list("code", flat=True)),
    )


def test_depot_avec_ses_liens(client, world: World):
    sp = ProfessionalSituation.objects.create(competence=world.design, code="SP1.1", text="Étude")
    client.force_login(world.alice)
    payload = {
        "situation": str(world.sae.pk),
        "title": "Mesures",
        "body": "relevés",
        "outcomes": [str(world.a1.pk), str(world.b1.pk)],
        "components": [str(world.ce1.pk)],
        "professional_situations": [str(sp.pk)],
    }
    response = client.post(TRACES, payload)  # multipart : listes en clés répétées
    assert response.status_code == 201, response.json()
    data = response.json()
    assert {o["code"] for o in data["outcomes"]} == {"AC11.01", "AC12.01"}
    assert data["components"] == [{"id": world.ce1.pk, "code": "CE1.01", "text": "en respectant les normes"}]
    assert data["professional_situations"] == [{"uuid": str(sp.pk), "code": "SP1.1", "text": "Étude"}]
    assert links(Trace.objects.get(pk=data["uuid"])) == ({"AC11.01", "AC12.01"}, {"CE1.01"}, {"SP1.1"})


def test_depot_sans_lien(client, world: World):
    client.force_login(world.alice)
    response = client.post(TRACES, {"situation": str(world.sae.pk), "title": "x", "body": "y"})
    assert response.status_code == 201
    assert response.json()["outcomes"] == []


def test_corriger_les_liens(client, world: World):
    client.force_login(world.alice)
    url = f"{TRACES}{world.trace.pk}/"
    response = client.patch(url, {"outcomes": [str(world.a2.pk)]}, content_type="application/json")
    assert response.status_code == 200, response.json()
    assert links(world.trace) == ({"AC11.02"}, set(), set())
    client.patch(url, {"outcomes": []}, content_type="application/json")
    assert links(world.trace) == (set(), set(), set())


@pytest.mark.parametrize(
    ("field", "element", "message"),
    [
        ("outcomes", lambda w: w.a_level2, "niveaux ouverts"),  # niveau 2 en S1
        (
            "outcomes",
            lambda w: LearningOutcome.objects.get(code="AC32.01"),
            "niveaux ouverts",
        ),  # compétence pas ouverte
        ("outcomes", lambda w: LearningOutcome.objects.get(code="AC41.01"), "niveaux ouverts"),  # autre parcours
        (
            "outcomes",
            lambda w: LearningOutcomeFactory.create(level__competence__programme=ProgrammeFactory.create(code="MMI")),
            "niveaux ouverts",
        ),  # autre référentiel
        (
            "components",
            lambda w: EssentialComponent.objects.create(competence=w.later, code="CE3.01", text="x"),
            "CE des compétences",
        ),
        (
            "professional_situations",
            lambda w: ProfessionalSituation.objects.create(competence=w.track_comp, code="SP4", text="x"),
            "situations professionnelles des compétences",
        ),
    ],
)
def test_liens_hors_du_pae_refuses(client, world: World, field, element, message):
    client.force_login(world.alice)
    url = f"{TRACES}{world.trace.pk}/"
    pk = str(element(world).pk)
    response = client.patch(url, {field: [pk]}, content_type="application/json")
    assert response.status_code == 400
    assert message in response.json()[field][0]
    payload = {"situation": str(world.sae.pk), "title": "x", "body": "y", field: [pk]}
    assert client.post(TRACES, payload).status_code == 400
    assert Trace.objects.count() == 1


def test_traces_d_un_ac(client, world: World):
    world.trace.outcomes.add(world.a1)
    Trace.objects.create(owner=world.alice, situation=world.sae, title="Autre", body="x")
    client.force_login(world.alice)
    assert [t["title"] for t in client.get(TRACES, {"outcome": str(world.a1.pk)}).json()["results"]] == ["Prototype"]
    assert client.get(TRACES, {"outcome": "pas-un-uuid"}).json()["count"] == 0


def test_la_preuve_reprend_les_liens_de_la_trace(client, world: World):
    world.trace.outcomes.set([world.a1, world.b1])  # b1 : compétence Vérifier, hors de ce PAÉ
    world.trace.components.set([world.ce1, world.ce_verify])
    client.force_login(world.alice)
    payload = {"portfolio": str(portfolio(world).pk), "traces": [str(world.trace.pk)]}
    response = client.post("/api/v1/proofs/", payload, content_type="application/json")
    assert response.status_code == 201, response.json()
    proof = Proof.objects.get(pk=response.json()["uuid"])
    assert list(proof.outcomes.values_list("code", flat=True)) == ["AC11.01"]
    assert list(proof.components.values_list("code", flat=True)) == ["CE1.01"]


def test_la_preuve_garde_les_ac_choisis(client, world: World):
    world.trace.outcomes.set([world.a1])
    client.force_login(world.alice)
    payload = {"portfolio": str(portfolio(world).pk), "traces": [str(world.trace.pk)], "outcomes": [], "components": []}
    response = client.post("/api/v1/proofs/", payload, content_type="application/json")
    assert response.status_code == 201, response.json()
    assert Proof.objects.get(pk=response.json()["uuid"]).outcomes.count() == 0


def test_modifier_l_analyse_seule_garde_les_ac(client, world: World):
    p = proof(world, outcomes=[world.a1])
    client.force_login(world.alice)
    response = client.patch(
        f"/api/v1/proofs/{p.pk}/", {"analysis": {"why": "x", "how": "", "mine": ""}}, content_type="application/json"
    )
    assert response.status_code == 200, response.json()
    assert list(p.outcomes.values_list("code", flat=True)) == ["AC11.01"]
