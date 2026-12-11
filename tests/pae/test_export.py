"""Export du PAÉ tel qu'il est, en HTML et en Markdown."""

from __future__ import annotations

import pytest
from django.utils import timezone

from apps.authz.roles import Role
from apps.pae.export import portfolio_document
from apps.pae.models import Assessment, ImprovementAxis, OutcomeAssessment, Positioning
from apps.traces.models import Trace
from tests.factories import StudentFactory
from tests.pae.world import ANALYSIS, World, portfolio, proof

pytestmark = [pytest.mark.django_db, pytest.mark.api]


def url(world: World, kind: str | None = None) -> str:
    base = f"/api/v1/portfolios/{portfolio(world).pk}/export/"
    return f"{base}?as={kind}" if kind else base


@pytest.fixture
def filled(world: World) -> World:
    """Une preuve complète (AC11.01), une évaluation publiée, un positionnement, un axe."""
    world.trace.url = "https://example.org/rapport"
    world.trace.save()
    p = proof(world, outcomes=[world.a1], analysis=ANALYSIS)
    p.components.add(world.ce1)
    lead = world.promo.staff(Role.DIRECTOR)
    assessment = Assessment.objects.create(
        student=world.alice, situation=world.sae, created_by=lead, published_at=timezone.now(), published_by=lead
    )
    OutcomeAssessment.objects.create(assessment=assessment, outcome=world.a1, level="acquired")
    OutcomeAssessment.objects.create(assessment=assessment, outcome=world.a2, level="in_progress")
    ImprovementAxis.objects.create(assessment=assessment, text="Justifier le choix des composants").outcomes.add(
        world.a2
    )
    Positioning.objects.create(student=world.alice, outcome=world.a2, value="in_progress", situation=world.sae)
    Assessment.objects.create(student=world.alice, situation=world.sae, created_by=lead)  # brouillon : jamais exporté
    return world


def test_document(filled: World):
    doc = portfolio_document(portfolio(filled))
    assert doc["competence"]["short_name"] == "Concevoir"
    assert (doc["level"], doc["proven_count"], len(doc["outcomes"])) == (1, 1, 2)
    a1, a2 = doc["outcomes"]
    assert a1["current"]["label"] == "Acquis" and a1["current"]["situation"] == "SAÉ 1.01"
    assert [v["label"] for v in a1["validations"]] == ["Acquis"]
    assert a1["proofs"] == ["Prototype"]
    assert (a2["current"]["label"], a2["positioning"], a2["axes"]) == (
        "En cours d'acquisition",
        "En cours d'acquisition",
        ["Justifier le choix des composants"],
    )
    [p] = doc["proofs"]
    assert p["complete"] is True
    assert p["components"] == [{"code": "CE1.01", "text": "en respectant les normes"}]
    assert ("Qui ?", "seul") in p["context"]


def test_export_html(client, filled: World):
    client.force_login(filled.alice)
    response = client.get(url(filled))
    assert response.status_code == 200
    assert response["Content-Type"] == "text/html; charset=utf-8"
    assert response["Content-Disposition"].startswith('attachment; filename="pae-concevoir-')
    html = response.content.decode()
    assert "<h1>PAÉ 1. Concevoir</h1>" in html
    assert "Apprentissages critiques (1 / 2 prouvés)" in html
    assert "ondulation &lt; 50 mV" in html  # texte de l'étudiant échappé
    assert '<a href="https://example.org/rapport" rel="noopener noreferrer">' in html
    assert "Axes de progrès : Justifier le choix des composants" in html


def test_export_markdown(client, filled: World):
    client.force_login(filled.alice)
    response = client.get(url(filled, "markdown"))
    assert response.status_code == 200
    assert response["Content-Type"] == "text/markdown; charset=utf-8"
    assert response["Content-Disposition"].endswith('.md"')
    md = response.content.decode()
    assert md.startswith("# PAÉ 1. Concevoir\n")
    assert "## Apprentissages critiques (1 / 2 prouvés)" in md
    assert "### AC11.01 " in md
    assert "- Évaluation : Acquis (" in md
    assert "### 1. Prototype (complète)" in md
    assert "ondulation &lt; 50 mV" in md  # ni balise ni mise en forme venues du texte saisi
    assert "\n\n\n" not in md


def test_texte_saisi_rendu_inerte(client, world: World):
    world.trace.title = "<script>alert(1)</script> **gras** [lien](http://x)"
    world.trace.save()
    proof(world, outcomes=[world.a1])
    client.force_login(world.alice)
    html = client.get(url(world)).content.decode()
    assert "<script>" not in html and "&lt;script&gt;" in html
    md = client.get(url(world, "markdown")).content.decode()
    assert "<script>" not in md
    assert "\\*\\*gras\\*\\* \\[lien\\](http://x)" in md


def test_pae_vide(client, world: World):
    client.force_login(world.alice)
    md = client.get(url(world, "markdown")).content.decode()
    assert "Aucune preuve pour l'instant." in md
    assert "Évaluation : non évalué" in md
    assert "Aucune preuve pour l'instant." in client.get(url(world)).content.decode()


def test_preuve_dont_la_trace_est_supprimee(client, world: World):
    proof(world, outcomes=[world.a1])
    Trace.objects.filter(pk=world.trace.pk).update(deleted_at=timezone.now())
    assert portfolio_document(portfolio(world))["proofs"] == []


def test_format_inconnu(client, world: World):
    client.force_login(world.alice)
    response = client.get(url(world, "docx"))
    assert response.status_code == 400
    assert "Format inconnu" in response.json()["as"]


@pytest.mark.security
def test_qui_peut_exporter(client, world: World):
    target = url(world)
    assert client.get(target).status_code == 401
    client.force_login(world.promo.bruno.student)
    assert client.get(target).status_code == 404  # PAÉ d'un autre étudiant
    client.force_login(world.promo.staff(Role.PAE_REFERENT))
    assert client.get(target).status_code == 200  # référent qui suit Alice
    client.force_login(StudentFactory.create())
    assert client.get(target).status_code == 404


@pytest.mark.unit
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("AC11.01 et 5,02 V", "AC11.01 et 5,02 V"),
        ("# titre", "\\# titre"),
        ("- puce\n2. liste\n> citation", "\\- puce\n2\\. liste\n&gt; citation"),
        ("a_b *c* `d` [e] f|g", "a\\_b \\*c\\* \\`d\\` \\[e\\] f\\|g"),
        ("<b>&", "&lt;b&gt;&amp;"),
    ],
)
def test_echappement_markdown(text, expected):
    from apps.pae.templatetags.markdown_export import md

    assert md(text) == expected
