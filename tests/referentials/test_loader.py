"""Chargement du référentiel GEII depuis le fichier YAML."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.referentials.loader import ReferentialError, load_referential
from apps.referentials.models import Competence, EssentialComponent, LearningOutcome, Level, Programme, Source, Track

from .conftest import GEII

pytestmark = [pytest.mark.django_db, pytest.mark.unit]


def test_comptes_attendus(geii):
    assert set(Track.objects.values_list("code", flat=True)) == {"ESE", "EGE", "ARI"}
    commons = Competence.objects.filter(track__isnull=True)
    assert list(commons.values_list("short_name", flat=True)) == ["Concevoir", "Vérifier", "Maintenir"]
    assert {c.track.code: c.short_name for c in Competence.objects.filter(track__isnull=False) if c.track} == {
        "ESE": "Implanter",
        "EGE": "Installer",
        "ARI": "Intégrer",
    }
    assert LearningOutcome.objects.count() == 30
    assert EssentialComponent.objects.count() == 6
    # Maintenir et les compétences de parcours commencent au niveau 2 (BUT2).
    assert list(Level.objects.filter(competence__short_name="Maintenir").values_list("number", flat=True)) == [2, 3]


def test_provenance(geii):
    assert LearningOutcome.objects.get(code="AC32.01").source == Source.INFERRED
    assert LearningOutcome.objects.get(code="AC21.02").text == "Prouver la pertinence de ses choix technologiques"
    assert LearningOutcome.objects.get(code="AC21.02").source == Source.PN2027
    assert set(EssentialComponent.objects.values_list("source", flat=True)) == {Source.PN2022}
    assert Level.objects.get(competence__short_name="Maintenir", number=2).source == Source.MISSING
    assert geii.status == Programme.Status.DRAFT
    assert "non validée" in geii.notice


def test_ordre_des_ac(geii):
    level = Level.objects.get(competence__short_name="Concevoir", number=1)
    assert list(level.outcomes.values_list("code", flat=True)) == ["AC11.01", "AC11.02", "AC11.03"]


def test_chargement_idempotent(geii):
    before = (Competence.objects.count(), LearningOutcome.objects.count(), Level.objects.count())
    report = load_referential(GEII)
    assert report.created == {}
    assert report.updated["AC"] == 30
    assert (Competence.objects.count(), LearningOutcome.objects.count(), Level.objects.count()) == before


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("- juste une liste", "programme"),
        ("programme: {code: X, name: Y}\ncompetences: []", "version"),
        (
            "programme: {code: X, version: V, name: Y}\ncompetences:\n  - {number: 1, short_name: A, name: B, track: ZZZ, levels: []}",
            "inconnu",
        ),
        (
            "programme: {code: X, version: V, name: Y}\ncompetences:\n  - {number: 1, short_name: A, name: B, levels: [{number: 1, source: faux, outcomes: []}]}",
            "provenance",
        ),
        ("programme: [", "Lecture impossible"),
    ],
)
def test_fichier_invalide_sans_effet(tmp_path, content, message):
    path = tmp_path / "ref.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ReferentialError, match=message):
        load_referential(path)
    assert not Programme.objects.exists()  # transaction annulée


def test_commande(tmp_path):
    out = StringIO()
    call_command("load_referential", str(GEII), stdout=out)
    assert "Créés : AC 30" in out.getvalue()
    with pytest.raises(CommandError, match="Lecture impossible"):
        call_command("load_referential", str(tmp_path / "absent.yaml"))


def test_libelles(geii):
    concevoir = Competence.objects.get(short_name="Concevoir")
    assert str(geii) == "GEII · PN 2027"
    assert str(concevoir) == "Concevoir"
    assert str(Track.objects.get(code="ESE")) == "ESE"
    assert str(concevoir.levels.get(number=1)) == "Concevoir · niveau 1"
    assert str(concevoir.components.first()) == "CE1.01"
    assert str(LearningOutcome.objects.get(code="AC11.01")) == "AC11.01"
