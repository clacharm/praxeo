"""Jeu de données des tests du PAÉ : un référentiel à quatre compétences, une SAÉ, une trace d'Alice."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.pae.models import Portfolio, Proof, ProofTrace
from apps.referentials.models import Competence, EssentialComponent, LearningOutcome
from apps.situations.models import Situation
from apps.traces.models import Trace
from tests.factories import CompetenceFactory, LearningOutcomeFactory, LevelFactory, TrackFactory
from tests.promo import Promo

DONE = {"who": "seul", "when": "octobre", "what": "câblage", "where": "salle B12"}
ANALYSIS = {"why": "ondulation < 50 mV", "how": "choix du condensateur", "mine": "j'ai fait le calcul"}


@dataclass
class World:
    promo: Promo
    design: Competence  # commune, niveau 1 : AC a1, a2 ; CE ce1
    verify: Competence  # commune, niveau 1 : AC b1
    later: Competence  # commune, à partir du niveau 2 : AC c2
    track_comp: Competence  # de parcours ESE, niveau 1
    a1: LearningOutcome
    a2: LearningOutcome
    a_level2: LearningOutcome
    b1: LearningOutcome
    ce1: EssentialComponent
    ce_verify: EssentialComponent
    sae: Situation
    trace: Trace  # trace d'Alice dans la SAÉ, contextualisée

    @property
    def alice(self) -> Any:
        return self.promo.alice.student


def build_world(promo) -> World:
    programme = promo.s1.programme
    design = CompetenceFactory.create(programme=programme, number=1, short_name="Concevoir")
    verify = CompetenceFactory.create(programme=programme, number=2, short_name="Vérifier")
    later = CompetenceFactory.create(programme=programme, number=3, short_name="Maintenir")
    track_comp = CompetenceFactory.create(
        programme=programme, number=4, short_name="Implanter", track=TrackFactory.create(programme=programme)
    )
    d1 = LevelFactory.create(competence=design, number=1)
    d2 = LevelFactory.create(competence=design, number=2)
    v1 = LevelFactory.create(competence=verify, number=1)
    LearningOutcomeFactory.create(level=LevelFactory.create(competence=later, number=2), code="AC32.01")
    LearningOutcomeFactory.create(level=LevelFactory.create(competence=track_comp, number=1), code="AC41.01")
    sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s1, title="SAÉ 1.01"
    )
    return World(
        promo=promo,
        design=design,
        verify=verify,
        later=later,
        track_comp=track_comp,
        a1=LearningOutcomeFactory.create(level=d1, code="AC11.01", order=1),
        a2=LearningOutcomeFactory.create(level=d1, code="AC11.02", order=2),
        a_level2=LearningOutcomeFactory.create(level=d2, code="AC21.01"),
        b1=LearningOutcomeFactory.create(level=v1, code="AC12.01"),
        ce1=EssentialComponent.objects.create(competence=design, code="CE1.01", text="en respectant les normes"),
        ce_verify=EssentialComponent.objects.create(competence=verify, code="CE2.01", text="avec rigueur"),
        sae=sae,
        trace=Trace.objects.create(
            owner=promo.alice.student, situation=sae, title="Prototype", body="x", context=DONE, context_status="done"
        ),
    )


def portfolio(world: World, student=None, competence=None) -> Portfolio:
    return Portfolio.objects.get_or_create(student=student or world.alice, competence=competence or world.design)[0]


def proof(world: World, trace=None, outcomes=(), traces=(), **kwargs) -> Proof:
    """Preuve de la trace donnée (par défaut celle du monde), suivie des ``traces`` supplémentaires."""
    used = [trace or world.trace, *traces]
    kwargs.setdefault("title", used[0].title)
    p = Proof.objects.create(portfolio=kwargs.pop("portfolio", None) or portfolio(world), **kwargs)
    for i, t in enumerate(used):
        ProofTrace.objects.create(proof=p, trace=t, order=i)
    p.outcomes.set(outcomes)
    return p
