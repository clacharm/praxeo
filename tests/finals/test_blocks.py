"""Composer le PAÉ final : blocs, réponses aux 5 critères, preuves validées, traces, images, trames."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.authz.roles import Role, ScopeType
from apps.finals.models import FinalBlock, FinalEvent, FinalRequest
from apps.pae.models import Assessment, OutcomeAssessment, Proof
from apps.traces.models import Trace
from tests.fixtures import make_images as img
from tests.pae.world import World, portfolio, proof

pytestmark = [pytest.mark.django_db, pytest.mark.api]

FINALS = "/api/v1/finals/"


def post(client, url, data):
    return client.post(url, data, content_type="application/json")


def make_request(world: World, templates: str = FinalRequest.Templates.GUIDED, due=None) -> FinalRequest:
    request = FinalRequest.objects.create(
        department=world.promo.geii,
        semester=world.promo.s1,
        due_at=due or timezone.now() + timedelta(days=10),
        templates=templates,
    )
    request.competences.set([world.design, world.verify])
    return request


@pytest.fixture
def opened(client, world):
    """Alice ouvre son PAÉ final (Concevoir, Vérifier) ; renvoie l'URL et les parties."""
    make_request(world)
    client.force_login(world.alice)
    final = client.get(FINALS).json()[0]
    return f"{FINALS}{final['uuid']}/", final["parts"][0], final["parts"][1]


def test_trame_guidee_ac_et_criteres(client, world, opened):
    url, design, verify = opened
    # Les AC du niveau ouvert, avec le dernier état publié.
    author = world.promo.staff(Role.DIRECTOR)
    assessment = Assessment.objects.create(
        student=world.alice, situation=world.sae, published_at=timezone.now(), created_by=author, published_by=author
    )
    OutcomeAssessment.objects.create(assessment=assessment, outcome=world.a1, level="acquired")
    final = client.get(url).json()
    assert [(o["code"], o["current"]) for o in final["parts"][0]["outcomes"]] == [
        ("AC11.01", "acquired"),
        ("AC11.02", ""),
    ]
    assert [o["code"] for o in verify["outcomes"]] == ["AC12.01"]

    # Une réponse par critère : créée, modifiée, retirée si vide.
    for criterion, text in [
        ("result", "Un prototype qui marche."),
        ("critical", "Trop lent."),
        ("result", "Deux prototypes."),
    ]:
        response = post(client, f"{url}set-criterion/", {"part": design["id"], "criterion": criterion, "text": text})
        assert response.status_code == 200, response.content
    blocks = response.json()["parts"][0]["blocks"]
    assert [(b["kind"], b["criterion"], b["text"]) for b in blocks] == [
        ("criterion", "result", "Deux prototypes."),
        ("criterion", "critical", "Trop lent."),
    ]
    cleared = post(client, f"{url}set-criterion/", {"part": design["id"], "criterion": "critical", "text": "  "})
    assert len(cleared.json()["parts"][0]["blocks"]) == 1
    post(
        client, f"{url}set-criterion/", {"part": design["id"], "criterion": "adaptation", "text": ""}
    )  # rien à retirer
    assert FinalBlock.objects.count() == 1

    # Une partie d'un autre PAÉ final est refusée.
    other = post(client, f"{url}set-criterion/", {"part": 999999, "criterion": "result", "text": "x"})
    assert "n'appartient pas" in other.json()["part"][0]


def test_preuves_validees_seulement(client, world, opened):
    url, design, verify = opened
    validated = proof(world, title="Alimentation validée", outcomes=[world.a1], state=Proof.State.VALIDATED)
    pending = proof(world, title="En attente", state=Proof.State.SUBMITTED)
    other = proof(world, portfolio=portfolio(world, competence=world.verify), state=Proof.State.VALIDATED)

    final = client.get(url).json()
    assert {(p["title"], p["state"]) for p in final["parts"][0]["available_proofs"]} == {
        ("Alimentation validée", "validated"),
        ("En attente", "submitted"),
    }
    for refused in (pending, other):
        response = post(client, f"{url}add-block/", {"part": design["id"], "kind": "proof", "proof": str(refused.pk)})
        assert "preuves validées" in response.json()["proof"][0]
    assert (
        "preuves validées"
        in post(client, f"{url}add-block/", {"part": design["id"], "kind": "proof"}).json()["proof"][0]
    )

    added = post(client, f"{url}add-block/", {"part": design["id"], "kind": "proof", "proof": str(validated.pk)})
    assert added.status_code == 200, added.content
    block = added.json()["parts"][0]["blocks"][0]
    assert block["proof"]["title"] == "Alimentation validée"
    assert block["proof"]["outcomes"] == ["AC11.01"]
    assert block["proof"]["analysis"]["why"] == ""
    assert [t["title"] for t in block["proof"]["traces"]] == ["Prototype"]
    again = post(client, f"{url}add-block/", {"part": design["id"], "kind": "proof", "proof": str(validated.pk)})
    assert "déjà" in again.json()["proof"][0]

    # L'équipe ne voit pas le sélecteur de preuves.
    client.force_login(world.promo.staff(Role.DIRECTOR))
    assert client.get(url).json()["parts"][0]["available_proofs"] == []


def test_blocs_libres_traces_et_ordre(client, world, opened):
    url, design, _ = opened
    add = lambda data: post(client, f"{url}add-block/", {"part": design["id"], **data})  # noqa: E731
    assert add({"kind": "heading", "text": "  "}).status_code == 400
    assert add({"kind": "heading", "text": "Mon projet"}).status_code == 200
    assert add({"kind": "quote", "text": "« Mesurer, c'est savoir. »"}).status_code == 200
    stranger = Trace.objects.create(owner=world.promo.bruno.student, situation=world.sae, title="Pas à moi")
    assert "vos traces" in add({"kind": "trace", "trace": str(stranger.pk)}).json()["trace"][0]
    assert "vos traces" in add({"kind": "trace"}).json()["trace"][0]
    response = add({"kind": "trace", "trace": str(world.trace.pk)})
    blocks = response.json()["parts"][0]["blocks"]
    assert [b["kind"] for b in blocks] == ["heading", "quote", "trace"]
    assert blocks[2]["trace"]["title"] == "Prototype"
    assert blocks[2]["trace"]["situation"] == "SAÉ 1.01"

    # Déplacer, modifier, supprimer.
    moved = post(client, f"{url}move-block/", {"block": blocks[2]["id"], "position": 0}).json()["parts"][0]["blocks"]
    assert [b["kind"] for b in moved] == ["trace", "heading", "quote"]
    last = post(client, f"{url}move-block/", {"block": blocks[2]["id"], "position": 99}).json()["parts"][0]["blocks"]
    assert [b["kind"] for b in last] == ["heading", "quote", "trace"]
    edited = post(client, f"{url}update-block/", {"block": blocks[0]["id"], "text": "Ma station météo"})
    assert edited.json()["parts"][0]["blocks"][0]["text"] == "Ma station météo"
    assert post(client, f"{url}update-block/", {"block": blocks[0]["id"], "text": " "}).status_code == 400
    assert (
        "pas de texte" in post(client, f"{url}update-block/", {"block": blocks[2]["id"], "text": "x"}).json()["text"][0]
    )
    assert post(client, f"{url}update-block/", {"block": blocks[2]["id"], "caption": "La carte"}).status_code == 200
    post(client, f"{url}remove-block/", {"block": blocks[1]["id"]})
    assert FinalBlock.objects.filter(kind="quote").count() == 0
    assert "n'appartient pas" in post(client, f"{url}remove-block/", {"block": 999999}).json()["block"][0]

    # Une trace supprimée depuis disparaît du document en cours.
    Trace.objects.filter(pk=world.trace.pk).update(deleted_at=timezone.now())
    assert client.get(url).json()["parts"][0]["blocks"][1]["trace"] is None


def test_image_lisible_par_qui_lit_le_pae_final(client, world, opened):
    url, design, _ = opened
    photo = SimpleUploadedFile("carte.png", img.png_rgba())
    response = client.post(f"{url}add-image/", {"part": design["id"], "file": photo, "caption": "La carte"})
    assert response.status_code == 200, response.content
    block = response.json()["parts"][0]["blocks"][0]
    assert (block["kind"], block["caption"], block["image"]["width"]) == ("image", "La carte", 40)
    pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4\n%\xe2\xe3\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF")
    assert "image" in client.post(f"{url}add-image/", {"part": design["id"], "file": pdf}).json()["file"][0]
    junk = SimpleUploadedFile("x.bin", b"\x00\x01binaire")
    assert "Type de fichier" in client.post(f"{url}add-image/", {"part": design["id"], "file": junk}).json()["file"][0]

    sha = block["image"]["sha256"]
    referent = world.promo.staff(Role.PAE_REFERENT, ScopeType.SEMESTER, world.promo.s1.pk)
    client.force_login(referent)
    assert client.get(f"/api/v1/files/{sha}").status_code == 200
    client.force_login(world.promo.bruno.student)
    assert client.get(f"/api/v1/files/{sha}").status_code == 404


def test_trames_imposees_ou_au_choix(client, world):
    make_request(world, FinalRequest.Templates.FREE)
    client.force_login(world.alice)
    final = client.get(FINALS).json()[0]
    url = f"{FINALS}{final['uuid']}/"
    assert final["template"] == "free"
    assert "imposée" in post(client, f"{url}set-template/", {"template": "guided"}).json()["template"][0]
    assert post(client, f"{url}set-template/", {"template": "free"}).status_code == 200

    FinalRequest.objects.update(templates=FinalRequest.Templates.CHOICE)
    post(client, f"{url}add-block/", {"part": final["parts"][0]["id"], "kind": "text", "text": "Rien ne se perd."})
    switched = post(client, f"{url}set-template/", {"template": "guided"}).json()
    assert switched["template"] == "guided"
    assert switched["parts"][0]["blocks"][0]["text"] == "Rien ne se perd."


def test_document_ferme_et_instantane(client, world, opened):
    url, design, _ = opened
    validated = proof(world, outcomes=[world.a1], state=Proof.State.VALIDATED)
    post(client, f"{url}add-block/", {"part": design["id"], "kind": "proof", "proof": str(validated.pk)})
    block = FinalBlock.objects.get()
    assert str(block).startswith("Preuve · ")
    assert post(client, f"{url}submit/", {}).status_code == 200
    snapshot = FinalEvent.objects.get(kind=FinalEvent.Kind.SUBMITTED).snapshot
    assert snapshot["parts"][0]["blocks"][0]["proof"]["title"] == "Prototype"
    assert snapshot["parts"][0]["available_proofs"] == []

    for action, data in [
        ("add-block", {"part": design["id"], "kind": "text", "text": "x"}),
        ("set-criterion", {"part": design["id"], "criterion": "result", "text": "x"}),
        ("update-block", {"block": block.pk, "caption": "x"}),
        ("remove-block", {"block": block.pk}),
        ("move-block", {"block": block.pk, "position": 0}),
        ("set-template", {"template": "guided"}),
    ]:
        assert "remis" in post(client, f"{url}{action}/", data).json()[0], action
    image = SimpleUploadedFile("carte.png", img.png_rgba())
    assert client.post(f"{url}add-image/", {"part": design["id"], "file": image}).status_code == 400
