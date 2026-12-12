"""PAÉ et preuves : ouverture, périmètres, écriture par l'étudiant, statut, liens avec les traces."""

from __future__ import annotations

from typing import Any

import pytest
from django.utils import timezone

from apps.authz.roles import Role, ScopeType
from apps.pae.models import Portfolio, Proof
from apps.pae.services import ensure_portfolios, open_competences, open_level
from apps.situations.models import Situation
from apps.traces.access import can_read_file
from apps.traces.models import StoredFile, Trace, TraceFile
from tests.factories import (
    UserFactory,
)
from tests.pae.world import ANALYSIS, DONE, World, portfolio, proof

pytestmark = [pytest.mark.django_db]

PORTFOLIOS = "/api/v1/portfolios/"
PROOFS = "/api/v1/proofs/"


def create(client, world: World, **data):
    payload = {"portfolio": str(portfolio(world).pk), "traces": [str(world.trace.pk)], **data}
    return client.post(PROOFS, payload, content_type="application/json")


# --- Ouverture des PAÉ ------------------------------------------------------------------


@pytest.mark.unit
def test_competences_ouvertes_selon_semestre_et_parcours(world):
    promo = world.promo
    assert open_level(None) == 0
    assert list(open_competences(None)) == []
    assert open_level(promo.alice) == 1 and open_level(promo.chloe) == 2
    assert set(open_competences(promo.alice)) == {world.design, world.verify}
    assert set(open_competences(promo.chloe)) == {world.design, world.verify, world.later}
    promo.bruno.track = world.track_comp.track
    promo.bruno.save()
    assert set(open_competences(promo.bruno)) == {world.design, world.verify, world.track_comp}


@pytest.mark.unit
def test_ouverture_idempotente(world):
    ensure_portfolios(world.alice)
    ensure_portfolios(world.alice)
    assert Portfolio.objects.filter(student=world.alice).count() == 2
    ensure_portfolios(UserFactory.create())  # sans inscription : rien
    assert Portfolio.objects.count() == 2
    p = Portfolio.objects.get(student=world.alice, competence=world.design)
    assert str(p) == f"{world.alice} · Concevoir"
    made = proof(world)
    assert str(made) == f"Prototype → {p}"
    assert str(made.links.get()) == f"{world.trace} ∈ {made}"


@pytest.mark.api
def test_etudiant_ouvre_et_liste_ses_pae(client, world):
    client.force_login(world.alice)
    p = proof(world, outcomes=[world.a1], analysis=ANALYSIS, state=Proof.State.VALIDATED)
    proof(world, outcomes=[world.a2])  # incomplète (analyse vide), pas validée : a2 n'est pas prouvé
    data = client.get(PORTFOLIOS).json()
    assert [r["competence"]["short_name"] for r in data["results"]] == ["Concevoir", "Vérifier"]
    design = data["results"][0]
    assert design["uuid"] == str(p.portfolio_id)
    assert design["level"] == 1
    assert (design["proof_count"], design["complete_count"]) == (2, 1)
    assert (design["outcome_count"], design["proven_outcome_count"]) == (2, 1)


@pytest.mark.api
def test_detail_ac_ouverts_et_ce(client, world):
    client.force_login(world.alice)
    proof(world, outcomes=[world.a1])
    data = client.get(f"{PORTFOLIOS}{portfolio(world).pk}/").json()
    assert [(o["code"], o["level"], o["proof_count"]) for o in data["outcomes"]] == [
        ("AC11.01", 1, 1),
        ("AC11.02", 1, 0),
    ]
    assert [c["code"] for c in data["components"]] == ["CE1.01"]
    assert data["can_edit"] is True


@pytest.mark.api
def test_pae_vivant_traces_sous_chaque_ac(client, world):
    promo = world.promo
    other = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s1, title="SAÉ 1.02"
    )
    world.trace.outcomes.set([world.a1, world.a2])
    later = Trace.objects.create(owner=world.alice, situation=other, title="Mesures", body="x")
    later.outcomes.set([world.a1, world.a_level2])  # le second AC n'est pas encore ouvert
    gone = Trace.objects.create(
        owner=world.alice, situation=other, title="Supprimée", body="x", deleted_at=timezone.now()
    )
    gone.outcomes.set([world.a1])
    closed = Trace.objects.create(owner=world.alice, situation=other, title="Niveau 2", body="x")
    closed.outcomes.set([world.a_level2])  # AC pas encore ouvert
    bruno = Trace.objects.create(owner=promo.bruno.student, situation=world.sae, title="De Bruno", body="x")
    bruno.outcomes.set([world.a1])
    proof(world, outcomes=[world.a1])

    def traces(user) -> dict[str, list[tuple[str, str, bool]]]:
        client.force_login(user)
        data = client.get(f"{PORTFOLIOS}{portfolio(world).pk}/").json()
        return {o["code"]: [(t["title"], t["situation"], t["in_proof"]) for t in o["traces"]] for o in data["outcomes"]}

    assert traces(world.alice) == {
        "AC11.01": [("Mesures", "SAÉ 1.02", False), ("Prototype", "SAÉ 1.01", True)],
        "AC11.02": [("Prototype", "SAÉ 1.01", True)],
    }
    # Le responsable de la SAÉ 1.01 ne voit que les traces de sa SAÉ.
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, world.sae.pk)
    assert traces(lead) == {"AC11.01": [("Prototype", "SAÉ 1.01", True)], "AC11.02": [("Prototype", "SAÉ 1.01", True)]}
    # Le directeur voit tout le PAÉ vivant.
    assert traces(promo.staff(Role.DIRECTOR))["AC11.01"][0][0] == "Mesures"


@pytest.mark.unit
def test_pae_vivant_sans_requete():
    from apps.pae.serializers import PortfolioDetailSerializer

    assert PortfolioDetailSerializer(context={})._traces_by_outcome(None, []) == {}  # type: ignore[arg-type]


@pytest.mark.api
def test_equipe_ouvre_les_pae_d_un_etudiant_suivi(client, world):
    promo = world.promo
    director = promo.staff(Role.DIRECTOR)
    client.force_login(director)
    data = client.get(PORTFOLIOS, {"student": str(world.alice.uuid)}).json()
    assert data["count"] == 2
    assert data["results"][0]["level"] == 1
    detail = client.get(f"{PORTFOLIOS}{data['results'][0]['uuid']}/").json()
    assert detail["can_edit"] is False
    # Hors de son département : rien n'est ouvert, rien n'est vu.
    client.force_login(promo.staff(Role.DIRECTOR, department=promo.other))
    assert client.get(PORTFOLIOS, {"student": str(promo.bruno.student.uuid)}).json()["count"] == 0
    assert not Portfolio.objects.filter(student=promo.bruno.student).exists()
    assert client.get(PORTFOLIOS, {"student": "pas-un-uuid"}).json()["count"] == 0
    assert client.get(PORTFOLIOS, {"student": str(director.uuid)}).json()["count"] == 0  # pas un étudiant


# --- Périmètres -------------------------------------------------------------------------


@pytest.mark.security
def test_matrice_de_lecture(client, world):
    promo = world.promo
    alice_design = portfolio(world)
    bruno_design = portfolio(world, student=promo.bruno.student)
    alice_verify = portfolio(world, competence=world.verify)

    def visible(user) -> set:
        client.force_login(user)
        return {r["uuid"] for r in client.get(PORTFOLIOS).json()["results"]}

    every = {str(alice_design.pk), str(bruno_design.pk), str(alice_verify.pk)}
    assert visible(promo.staff(Role.DIRECTOR)) == every
    assert visible(promo.staff(Role.DIRECTOR, department=promo.other)) == set()
    referent_td1 = promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk)
    assert visible(referent_td1) == {str(alice_design.pk), str(alice_verify.pk)}
    design_lead = promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk)
    assert visible(design_lead) == {str(alice_design.pk), str(bruno_design.pk)}
    foreign_lead = promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk, department=promo.other)
    assert visible(foreign_lead) == set()
    # L'équipe d'une SAÉ voit les PAÉ des étudiants de son public, et seulement eux.
    assert visible(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, world.sae.pk)) == every
    world.sae.audience_groups.set([promo.td2])
    teacher = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, world.sae.pk)
    assert visible(teacher) == {str(bruno_design.pk)}
    foreign_teacher = promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, world.sae.pk, department=promo.other)
    assert visible(foreign_teacher) == set()
    client.force_login(promo.bruno.student)
    assert client.get(f"{PORTFOLIOS}{alice_design.pk}/").status_code == 404


@pytest.mark.security
def test_preuves_visibles_de_l_equipe_de_la_situation(client, world):
    promo = world.promo
    p = proof(world)
    other_sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s1, title="SAÉ 1.02"
    )
    s3_sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s3, title="SAÉ 3.01"
    )
    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, world.sae.pk))
    assert [r["uuid"] for r in client.get(PROOFS).json()["results"]] == [str(p.pk)]
    # Une autre SAÉ du même semestre : Alice en fait partie, sa preuve est visible par son PAÉ.
    client.force_login(promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, other_sae.pk))
    assert client.get(PROOFS).json()["count"] == 1
    # Une SAÉ d'un autre semestre : rien.
    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s3_sae.pk))
    assert client.get(PROOFS).json()["count"] == 0
    client.force_login(promo.bruno.student)
    assert client.get(f"{PROOFS}{p.pk}/").status_code == 404


@pytest.mark.security
def test_fichiers_lisibles_par_qui_voit_la_preuve(world):
    promo = world.promo
    stored = StoredFile.objects.create(sha256="c" * 64, size=1, mime="image/jpeg", storage_key="c.jpg")
    TraceFile.objects.create(trace=world.trace, stored_file=stored)
    design_lead = promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk)
    assert not can_read_file(design_lead, stored)  # la trace seule ne lui est pas visible
    proof(world)
    assert can_read_file(design_lead, stored)
    assert not can_read_file(promo.bruno.student, stored)


# --- Écriture des preuves ---------------------------------------------------------------


@pytest.mark.api
def test_ajout_d_une_preuve(client, world):
    client.force_login(world.alice)
    response = create(
        client, world, outcomes=[str(world.a1.pk)], components=[world.ce1.pk], analysis={**ANALYSIS, "why": "  x  "}
    )
    assert response.status_code == 201, response.content
    data = response.json()
    assert data["status"] == "complete"
    assert data["order"] == 0
    assert data["analysis"]["why"] == "x"
    assert [o["code"] for o in data["outcomes"]] == ["AC11.01"]
    assert [c["code"] for c in data["components"]] == ["CE1.01"]
    assert data["competence"]["short_name"] == "Concevoir"
    assert [t["uuid"] for t in data["traces"]] == [str(world.trace.pk)]
    assert data["can_edit"] is True
    second = create(client, world).json()  # même trace, même PAÉ : un autre usage
    assert (second["order"], second["status"]) == (1, "incomplete")


@pytest.mark.security
@pytest.mark.parametrize(
    "case",
    ["trace_d_un_autre", "trace_supprimee", "pae_d_un_autre", "ac_autre_competence", "ac_niveau_ferme", "ce_autre"],
)
def test_ajout_refuse(client, world, case):
    promo = world.promo
    client.force_login(world.alice)
    data: dict[str, Any] = {}
    if case == "trace_d_un_autre":
        data["traces"] = [str(Trace.objects.create(owner=promo.bruno.student, situation=world.sae, body="b").pk)]
    elif case == "trace_supprimee":
        data["traces"] = [
            str(Trace.objects.create(owner=world.alice, situation=world.sae, body="d", deleted_at=timezone.now()).pk)
        ]
    elif case == "pae_d_un_autre":
        data["portfolio"] = str(portfolio(world, student=promo.bruno.student).pk)
    elif case == "ac_autre_competence":
        data["outcomes"] = [str(world.b1.pk)]
    elif case == "ac_niveau_ferme":
        data["outcomes"] = [str(world.a_level2.pk)]
    else:
        data["components"] = [world.ce_verify.pk]
    response = create(client, world, **data)
    assert response.status_code == 400, response.content
    assert not Proof.objects.exists()


@pytest.mark.security
def test_l_equipe_ne_cree_pas_de_preuve(client, world):
    client.force_login(world.promo.staff(Role.DIRECTOR))
    assert create(client, world).status_code == 400  # aucun PAÉ ni trace à lui
    assert not Proof.objects.exists()


@pytest.mark.api
def test_modification_et_statut(client, world):
    p = proof(world)
    client.force_login(world.alice)
    url = f"{PROOFS}{p.pk}/"
    assert client.get(url).json()["status"] == "incomplete"
    other = portfolio(world, competence=world.verify)
    response = client.patch(
        url,
        {
            "analysis": ANALYSIS,
            "outcomes": [str(world.a1.pk), str(world.a2.pk)],
            "order": 4,
            "portfolio": str(other.pk),
        },
        content_type="application/json",
    )
    assert response.status_code == 200, response.content
    assert (response.json()["status"], response.json()["order"]) == ("complete", 4)
    p.refresh_from_db()
    assert p.portfolio_id != other.pk  # le PAÉ d'une preuve ne change pas
    # La contextualisation de la trace compte : la décontextualiser rend la preuve incomplète.
    Trace.objects.filter(pk=world.trace.pk).update(context_status="to_contextualize")
    assert client.get(url).json()["status"] == "incomplete"
    assert client.patch(url, {"outcomes": [str(world.b1.pk)]}, content_type="application/json").status_code == 400


@pytest.mark.security
def test_seul_l_etudiant_modifie_et_retire(client, world):
    p = proof(world)
    url = f"{PROOFS}{p.pk}/"
    client.force_login(world.promo.staff(Role.DIRECTOR))
    assert client.get(url).json()["can_edit"] is False
    assert client.patch(url, {"order": 2}, content_type="application/json").status_code == 403
    assert client.delete(url).status_code == 403
    client.force_login(world.alice)
    assert client.put(url, {}, content_type="application/json").status_code == 405
    assert client.delete(url).status_code == 204
    assert not Proof.objects.exists()


@pytest.mark.api
def test_filtres_des_preuves(client, world):
    p = proof(world)
    proof(world, portfolio=portfolio(world, competence=world.verify))
    client.force_login(world.alice)

    def count(**params) -> int:
        return client.get(PROOFS, params).json()["count"]

    assert count() == 2
    assert count(portfolio=str(p.portfolio_id)) == 1
    assert count(trace=str(world.trace.pk)) == 2
    assert count(situation=str(world.sae.pk)) == 2
    assert count(portfolio="pas-un-uuid") == 0


# --- Liens avec les traces --------------------------------------------------------------


@pytest.mark.api
def test_trace_utilisee_non_supprimable(client, world):
    p = proof(world)
    client.force_login(world.alice)
    url = f"/api/v1/traces/{world.trace.pk}/"
    response = client.delete(url)
    assert response.status_code == 400
    assert "retirez d'abord la preuve" in response.content.decode()
    client.delete(f"{PROOFS}{p.pk}/")
    assert client.delete(url).status_code == 204


@pytest.mark.api
def test_usages_et_filtre_used(client, world):
    p = proof(world)
    unused = Trace.objects.create(owner=world.alice, situation=world.sae, body="pas encore utilisée")
    client.force_login(world.alice)
    data = client.get(f"/api/v1/traces/{world.trace.pk}/").json()
    assert data["uses"] == [{"proof": str(p.pk), "portfolio": str(p.portfolio_id), "competence": "Concevoir"}]
    assert [t["uuid"] for t in client.get("/api/v1/traces/", {"used": "true"}).json()["results"]] == [
        str(world.trace.pk)
    ]
    assert [t["uuid"] for t in client.get("/api/v1/traces/", {"used": "false"}).json()["results"]] == [str(unused.pk)]
    client.force_login(world.promo.staff(Role.DIRECTOR))
    assert client.get(f"/api/v1/traces/{world.trace.pk}/").json()["uses"] == []  # au propriétaire seulement


@pytest.mark.security
def test_preuve_d_une_trace_supprimee_invisible(client, world):
    p = proof(world)
    Trace.objects.filter(pk=world.trace.pk).update(deleted_at=timezone.now())
    client.force_login(world.alice)
    assert client.get(f"{PROOFS}{p.pk}/").status_code == 404
    assert client.get(PORTFOLIOS).json()["results"][0]["proof_count"] == 0


# --- Administration ---------------------------------------------------------------------


def test_admin(admin_client, world):
    p = proof(world)
    for url in (
        "/admin/pae/portfolio/",
        f"/admin/pae/portfolio/{p.portfolio_id}/change/",
        "/admin/pae/proof/",
        f"/admin/pae/proof/{p.pk}/change/",
    ):
        assert admin_client.get(url).status_code == 200, url


# --- Preuves à plusieurs traces -----------------------------------------------------------


def s3_trace(world: World, **kwargs: Any) -> tuple[Situation, Trace]:
    """Une SAÉ d'un autre semestre, hors du public d'Alice, où elle a pourtant une trace (reprise d'un dépôt)."""
    sae = Situation.objects.create(
        department=world.promo.geii, kind="sae", origin="institutional", semester=world.promo.s3, title="SAÉ 3.01"
    )
    fields = {"title": "Mesures", "body": "y", "context": DONE, "context_status": "done", **kwargs}
    return sae, Trace.objects.create(owner=world.alice, situation=sae, **fields)


@pytest.mark.api
def test_preuve_de_plusieurs_traces_de_plusieurs_sae(client, world):
    sae3, mesures = s3_trace(world)
    mesures.outcomes.set([world.a2])
    world.trace.outcomes.set([world.a1])
    mesures.components.set([world.ce1])
    client.force_login(world.alice)
    response = create(client, world, traces=[str(mesures.pk), str(world.trace.pk)])
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["title"] == "Mesures"  # par défaut, celui de la première trace
    assert [t["title"] for t in body["traces"]] == ["Mesures", "Prototype"]
    assert [s["title"] for s in body["situations"]] == ["SAÉ 3.01", "SAÉ 1.01"]
    assert {o["code"] for o in body["outcomes"]} == {"AC11.01", "AC11.02"}
    assert [c["code"] for c in body["components"]] == ["CE1.01"]
    assert body["student"]["uuid"] == str(world.alice.uuid)
    # Les filtres par trace et par situation trouvent la preuve par n'importe laquelle de ses traces.
    for query in (f"trace={mesures.pk}", f"situation={sae3.pk}", f"situation={world.sae.pk}"):
        assert client.get(f"{PROOFS}?{query}").json()["count"] == 1, query
    assert client.get(f"{PROOFS}?situation=pas-un-uuid").json()["count"] == 0
    # Les deux traces savent qu'elles servent de preuve, et ne peuvent plus être supprimées.
    assert client.get(f"/api/v1/traces/{mesures.pk}/").json()["uses"][0]["proof"] == body["uuid"]
    assert client.delete(f"/api/v1/traces/{mesures.pk}/").status_code == 400


@pytest.mark.api
def test_titre_et_traces_modifiables(client, world):
    p = proof(world, outcomes=[world.a1], analysis=ANALYSIS)
    _, mesures = s3_trace(world, context_status="to_contextualize")
    client.force_login(world.alice)
    url = f"{PROOFS}{p.pk}/"
    assert client.get(url).json()["status"] == "complete"
    payload = {"title": "  Un prototype mesuré  ", "traces": [str(mesures.pk), str(world.trace.pk)]}
    response = client.patch(url, payload, content_type="application/json")
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["title"] == "Un prototype mesuré"
    assert [t["title"] for t in body["traces"]] == ["Mesures", "Prototype"]
    assert body["status"] == "incomplete"  # une des traces n'est pas contextualisée
    response = client.patch(url, {"traces": [str(world.trace.pk)]}, content_type="application/json")
    assert [t["title"] for t in response.json()["traces"]] == ["Prototype"]
    assert response.json()["status"] == "complete"


@pytest.mark.api
def test_traces_d_une_preuve_validees(client, world):
    promo = world.promo
    bruno_trace = Trace.objects.create(owner=promo.bruno.student, situation=world.sae, title="Bruno", body="z")
    deleted = Trace.objects.create(owner=world.alice, situation=world.sae, body="d", deleted_at=timezone.now())
    client.force_login(world.alice)
    trace = str(world.trace.pk)
    for traces in ([], [trace, trace], [str(bruno_trace.pk)], [str(deleted.pk)]):
        response = create(client, world, traces=traces)
        assert response.status_code == 400, traces
        assert "traces" in response.json()
    assert create(client, world, title="   ").status_code == 400
    assert not Proof.objects.exists()


@pytest.mark.security
def test_preuve_vue_par_l_equipe_de_chacune_de_ses_sae(client, world):
    promo = world.promo
    sae3, mesures = s3_trace(world)
    p = proof(world, traces=[mesures])
    # L'équipe de la SAÉ 3.01 ne suit pas Alice, mais une trace de la preuve vient de sa SAÉ.
    client.force_login(promo.staff(Role.SITUATION_TEACHER, ScopeType.SITUATION, sae3.pk))
    assert [r["uuid"] for r in client.get(PROOFS).json()["results"]] == [str(p.pk)]
    assert client.get(PORTFOLIOS).json()["count"] == 0
    response = client.get(f"{PROOFS}{p.pk}/").json()
    assert [t["title"] for t in response["traces"]] == ["Prototype", "Mesures"]
    assert response["can_edit"] is False


@pytest.mark.api
def test_traces_supprimees_d_une_preuve(client, world):
    _, mesures = s3_trace(world)
    p = proof(world, traces=[mesures], outcomes=[world.a1])
    client.force_login(world.alice)
    Trace.objects.filter(pk=mesures.pk).update(deleted_at=timezone.now())
    assert [t["title"] for t in client.get(f"{PROOFS}{p.pk}/").json()["traces"]] == ["Prototype"]
    assert client.get(f"{PORTFOLIOS}{p.portfolio_id}/").json()["proof_count"] == 1
    # Toutes ses traces supprimées : la preuve n'est plus montrée, ni comptée.
    Trace.objects.filter(pk=world.trace.pk).update(deleted_at=timezone.now())
    assert client.get(f"{PROOFS}{p.pk}/").status_code == 404
    assert client.get(f"{PORTFOLIOS}{p.portfolio_id}/").json()["proof_count"] == 0
