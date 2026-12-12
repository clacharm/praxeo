"""Évaluation des AC : droits, contrôles de publication, régression, lecture, progression, positionnement."""

from __future__ import annotations

from typing import Any

import pytest

from apps.authz.roles import Role, ScopeType
from apps.pae.assessment import assessment_department, axes_rule
from apps.pae.models import Assessment, CriterionAssessment, ImprovementAxis, OutcomeAssessment, Positioning
from apps.situations.models import Situation
from tests.factories import UserFactory
from tests.pae.world import World, portfolio, proof

pytestmark = [pytest.mark.django_db]

URL = "/api/v1/assessments/"
POSITIONINGS = "/api/v1/positionings/"


@pytest.fixture
def sae(world: World) -> Situation:
    world.sae.targeted_outcomes.set([world.a1, world.a2])
    return world.sae


@pytest.fixture
def lead(world: World, sae):
    return world.promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, sae.pk)


def line(outcome, level: str, comment: str = "", proofs=()) -> dict[str, Any]:
    return {"outcome": str(outcome.pk), "level": level, "comment": comment, "proofs": [str(p.pk) for p in proofs]}


def axis(text: str, *outcomes) -> dict[str, Any]:
    return {"text": text, "outcomes": [str(o.pk) for o in outcomes]}


def draft(client, world: World, situation=None, student=None, **data):
    payload: dict[str, Any] = {"student": str((student or world.alice).uuid), **data}
    if situation is not None:
        payload["situation"] = str(situation.pk)
    return client.post(URL, payload, content_type="application/json")


def publish(client, uuid: str, confirm: bool = False):
    return client.post(f"{URL}{uuid}/publish/", {"confirm_regression": confirm}, content_type="application/json")


def valid_payload(world: World) -> dict[str, Any]:
    """AC11.01 acquis (1 axe), AC11.02 non acquis (2 axes) : publiable."""
    return {
        "outcomes": [line(world.a1, "acquired"), line(world.a2, "nacq")],
        "axes": [axis("Chiffrer les contraintes", world.a1, world.a2), axis("Réaliser un prototype complet", world.a2)],
        "criteria": [{"criterion": "approach", "level": "acquired", "comment": "méthodique"}],
        "comment": "Bon oral.",
    }


# --- Création d'un brouillon -------------------------------------------------------------


@pytest.mark.api
def test_brouillon_par_le_responsable_de_la_situation(client, world, sae, lead):
    client.force_login(lead)
    p = proof(world, outcomes=[world.a1])
    payload = valid_payload(world)
    payload["outcomes"][0]["proofs"] = [str(p.pk)]
    response = draft(client, world, sae, **payload)
    assert response.status_code == 201, response.content
    data = response.json()
    assert data["published_at"] is None
    assert (data["can_edit"], data["can_publish"]) == (True, True)
    assert [a["uuid"] for a in data["assessors"]] == [str(lead.uuid)]
    assert [(o["outcome"]["code"], o["level"], o["proofs"]) for o in data["outcomes"]] == [
        ("AC11.01", "acquired", [str(p.pk)]),
        ("AC11.02", "nacq", []),
    ]
    assert [(a["text"], a["outcomes"]) for a in data["axes"]] == [
        ("Chiffrer les contraintes", ["AC11.01", "AC11.02"]),
        ("Réaliser un prototype complet", ["AC11.02"]),
    ]
    assert data["criteria"] == [
        {"criterion": "approach", "level": "acquired", "observed": None, "value": None, "comment": "méthodique"}
    ]
    assert (data["grid_version"]["title"], data["grid_version"]["number"]) == ("Grille multi-SAÉ", 1)
    assert data["situation"]["title"] == "SAÉ 1.01"
    # Un brouillon n'est vu que de ses co-évaluateurs.
    client.force_login(world.alice)
    assert client.get(URL).json()["count"] == 0
    client.force_login(world.promo.staff(Role.DIRECTOR))
    assert client.get(URL).json()["count"] == 0


@pytest.mark.security
@pytest.mark.parametrize("who", ["director", "other_lead", "student"])
def test_seuls_les_responsables_evaluent(client, world, sae, who):
    promo = world.promo
    other = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s1, title="SAÉ 1.02"
    )
    user = {
        "director": promo.staff(Role.DIRECTOR),
        "other_lead": promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, other.pk),
        "student": promo.bruno.student,
    }[who]
    client.force_login(user)
    assert draft(client, world, sae, outcomes=[line(world.a1, "acquired")]).status_code == 403
    assert not Assessment.objects.exists()


@pytest.mark.security
@pytest.mark.parametrize(
    "case",
    [
        "etudiant_hors_situation",
        "ac_non_vise",
        "ac_niveau_ferme",
        "ac_en_double",
        "critere_en_double",
        "axe_sur_ac_non_evalue",
        "axe_sans_ac",
        "preuve_d_un_autre",
        "coevaluateur_sans_role",
    ],
)
def test_brouillon_refuse(client, world, sae, lead, case):
    promo = world.promo
    client.force_login(lead)
    data: dict[str, Any] = {"outcomes": [line(world.a1, "acquired")]}
    student = None
    if case == "etudiant_hors_situation":
        student = promo.chloe.student  # inscrite en S3
    elif case == "ac_non_vise":
        data["outcomes"] = [line(world.b1, "acquired")]
    elif case == "ac_niveau_ferme":
        sae.targeted_outcomes.add(world.a_level2)
        data["outcomes"] = [line(world.a_level2, "acquired")]
    elif case == "ac_en_double":
        data["outcomes"] = [line(world.a1, "acquired"), line(world.a1, "nacq")]
    elif case == "critere_en_double":
        data["criteria"] = [{"criterion": "result", "level": "nacq"}, {"criterion": "result", "level": "acquired"}]
    elif case == "axe_sur_ac_non_evalue":
        data["axes"] = [axis("x", world.a2)]
    elif case == "axe_sans_ac":
        data["axes"] = [axis("x")]
    elif case == "preuve_d_un_autre":
        bruno_proof = proof(
            world,
            portfolio=portfolio(world, student=promo.bruno.student),
            trace=world.trace.__class__.objects.create(owner=promo.bruno.student, situation=sae, body="b"),
        )
        data["outcomes"] = [line(world.a1, "acquired", proofs=[bruno_proof])]
    else:
        data["assessors"] = [str(UserFactory.create().uuid)]
    response = draft(client, world, sae, student=student, **data)
    assert response.status_code == 400, response.content
    assert not Assessment.objects.exists()


@pytest.mark.api
def test_responsable_de_competence_sans_situation(client, world):
    promo = world.promo
    client.force_login(promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk))
    assert draft(client, world, outcomes=[line(world.b1, "acquired")]).status_code == 400  # pas sa compétence
    response = draft(client, world, outcomes=[line(world.a1, "acquired")], axes=[axis("x", world.a1)])
    assert response.status_code == 201, response.content
    assert response.json()["situation"] is None
    assert publish(client, response.json()["uuid"]).status_code == 200
    client.force_login(promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk, department=promo.other))
    assert draft(client, world, outcomes=[line(world.a1, "acquired")]).status_code == 403


# --- Modification et publication ---------------------------------------------------------


@pytest.mark.api
def test_modification_remplace_les_listes(client, world, sae, lead):
    client.force_login(lead)
    uuid = draft(client, world, sae, **valid_payload(world)).json()["uuid"]
    url = f"{URL}{uuid}/"
    response = client.patch(
        url, {"outcomes": [line(world.a2, "in_progress", "à revoir")]}, content_type="application/json"
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert [o["outcome"]["code"] for o in data["outcomes"]] == ["AC11.02"]
    # L'axe qui ne portait que sur AC11.01 n'existe plus ; l'autre ne garde que AC11.02.
    assert [(a["text"], a["outcomes"]) for a in data["axes"]] == [
        ("Chiffrer les contraintes", ["AC11.02"]),
        ("Réaliser un prototype complet", ["AC11.02"]),
    ]
    data = client.patch(url, {"criteria": [], "comment": "Revu."}, content_type="application/json").json()
    assert (data["criteria"], data["comment"]) == ([], "Revu.")
    # L'étudiant et la situation ne changent pas.
    client.patch(url, {"student": str(world.promo.bruno.student.uuid)}, content_type="application/json")
    assert Assessment.objects.get(pk=uuid).student == world.alice


@pytest.mark.api
def test_publication_controle_les_axes(client, world, sae, lead):
    client.force_login(lead)
    uuid = draft(
        client,
        world,
        sae,
        outcomes=[line(world.a1, "exceeded"), line(world.a2, "nacq")],
        axes=[axis("Un seul axe", world.a1, world.a2)],
    ).json()["uuid"]
    response = publish(client, uuid)
    assert response.status_code == 400
    assert response.json()["detail"] == [
        "AC11.01 (dépassé) : 0 axe(s) attendu(s), 1 saisi(s).",
        "AC11.01 : « dépassé » demande un commentaire.",
        "AC11.02 (non acquis) : 2 à 3 axe(s) attendu(s), 1 saisi(s).",
    ]
    client.patch(f"{URL}{uuid}/", valid_payload(world), content_type="application/json")
    response = publish(client, uuid)
    assert response.status_code == 200, response.content
    assert response.json()["published_at"] is not None
    assert (response.json()["can_edit"], response.json()["can_publish"]) == (False, False)
    # Définitive : ni republication, ni modification, ni suppression.
    assert publish(client, uuid).status_code == 403
    assert client.patch(f"{URL}{uuid}/", {"comment": "x"}, content_type="application/json").status_code == 403
    assert client.delete(f"{URL}{uuid}/").status_code == 403


@pytest.mark.api
def test_publication_vide_refusee_et_suppression_d_un_brouillon(client, world, sae, lead):
    client.force_login(lead)
    uuid = draft(client, world, sae).json()["uuid"]
    assert publish(client, uuid).json()["detail"] == "Évaluez au moins un AC ou un critère avant de publier."
    assert client.delete(f"{URL}{uuid}/").status_code == 204
    assert not Assessment.objects.exists()


@pytest.mark.unit
def test_regle_des_axes_reglable_par_departement(world, sae):
    geii = world.promo.geii
    assert axes_rule(geii)["acquired"] == (1, 1)
    geii.settings = {"axes_by_level": {"acquired": [0, 1], "inconnu": [1, 1], "nacq": "faux"}}
    geii.save()
    rule = axes_rule(geii)
    assert rule["acquired"] == (0, 1) and rule["nacq"] == (2, 3) and "inconnu" not in rule
    lonely = Assessment.objects.create(student=UserFactory.create(), created_by=UserFactory.create())
    assert assessment_department(lonely) is None
    assert axes_rule(None)["exceeded"] == (0, 0)


@pytest.mark.api
def test_regle_du_departement_appliquee(client, world, sae, lead):
    world.promo.geii.settings = {"axes_by_level": {"acquired": [0, 1]}}
    world.promo.geii.save()
    client.force_login(lead)
    uuid = draft(client, world, sae, outcomes=[line(world.a1, "acquired")]).json()["uuid"]
    assert publish(client, uuid).status_code == 200


@pytest.mark.security
def test_coevaluateur(client, world, sae, lead):
    colleague = world.promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, world.promo.td1.pk)
    client.force_login(lead)
    payload = {**valid_payload(world), "assessors": [str(lead.uuid), str(colleague.uuid)]}
    data = draft(client, world, sae, **payload).json()
    assert {a["uuid"] for a in data["assessors"]} == {str(lead.uuid), str(colleague.uuid)}
    client.force_login(colleague)
    detail = client.get(f"{URL}{data['uuid']}/").json()
    assert (detail["can_edit"], detail["can_publish"]) == (True, False)
    assert (
        client.patch(f"{URL}{data['uuid']}/", {"comment": "ajout"}, content_type="application/json").status_code == 200
    )
    assert publish(client, data["uuid"]).status_code == 403
    client.force_login(lead)
    response = client.patch(f"{URL}{data['uuid']}/", {"assessors": [str(lead.uuid)]}, content_type="application/json")
    assert [a["uuid"] for a in response.json()["assessors"]] == [str(lead.uuid)]
    assert publish(client, data["uuid"]).status_code == 200


@pytest.mark.security
def test_publieur_doit_couvrir_chaque_ac(client, world, sae, lead):
    """Un responsable de la situation ne publie pas l'AC qu'un co-évaluateur, responsable d'une autre compétence, a ajouté."""
    promo = world.promo
    verify_lead = promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.verify.pk)
    client.force_login(lead)
    uuid = draft(client, world, sae, assessors=[str(verify_lead.uuid)]).json()["uuid"]
    client.force_login(verify_lead)
    response = client.patch(
        f"{URL}{uuid}/",
        {"outcomes": [line(world.a1, "acquired"), line(world.b1, "acquired")], "axes": [axis("x", world.a1, world.b1)]},
        content_type="application/json",
    )
    assert response.status_code == 200, response.content
    client.force_login(lead)
    response = publish(client, uuid)
    assert response.status_code == 403
    assert "AC12.01" in response.json()["detail"]


# --- Régression --------------------------------------------------------------------------


@pytest.mark.api
def test_regression_confirmee_et_commentee(client, world, sae, lead):
    client.force_login(lead)
    first = draft(client, world, sae, outcomes=[line(world.a1, "acquired")], axes=[axis("x", world.a1)]).json()
    assert publish(client, first["uuid"]).status_code == 200
    second = draft(
        client, world, sae, outcomes=[line(world.a1, "in_progress")], axes=[axis("a", world.a1), axis("b", world.a1)]
    ).json()
    response = publish(client, second["uuid"])
    assert response.status_code == 400
    assert response.json()["code"] == "regression"
    assert response.json()["outcomes"] == ["AC11.01"]
    assert publish(client, second["uuid"], confirm=True).json()["detail"] == [
        "AC11.01 : une régression demande un commentaire."
    ]
    client.patch(
        f"{URL}{second['uuid']}/",
        {
            "outcomes": [line(world.a1, "in_progress", "le prototype ne fonctionne plus")],
            "axes": [axis("a", world.a1), axis("b", world.a1)],
        },
        content_type="application/json",
    )
    response = publish(client, second["uuid"], confirm=True)
    assert response.status_code == 200, response.content
    assert response.json()["outcomes"][0]["regression"] is True
    # La progression garde la validation passée et montre l'état courant, marqué en régression.
    client.force_login(world.alice)
    outcomes = client.get(f"/api/v1/portfolios/{portfolio(world).pk}/").json()["outcomes"]
    a1 = next(o for o in outcomes if o["code"] == "AC11.01")
    assert (a1["current"]["level"], a1["current"]["regression"]) == ("in_progress", True)
    assert [(v["level"], v["situation"]) for v in a1["validations"]] == [("acquired", "SAÉ 1.01")]
    assert a1["axes"] == ["a", "b"]


# --- Lecture -----------------------------------------------------------------------------


@pytest.mark.security
def test_lecture_des_evaluations_publiees(client, world, sae, lead):
    promo = world.promo
    client.force_login(lead)
    uuid = draft(client, world, sae, **valid_payload(world)).json()["uuid"]
    publish(client, uuid)

    def sees(user) -> bool:
        client.force_login(user)
        return client.get(URL).json()["count"] == 1

    assert sees(world.alice)
    assert sees(lead)
    assert sees(promo.staff(Role.DIRECTOR))
    assert sees(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk))
    assert sees(promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.verify.pk))
    assert not sees(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td2.pk))
    assert not sees(promo.bruno.student)
    assert not sees(promo.staff(Role.DIRECTOR, department=promo.other))
    client.force_login(world.alice)
    assert client.get(f"{URL}{uuid}/").json()["can_edit"] is False

    def count(**params) -> int:
        return client.get(URL, params).json()["count"]

    assert count(student=str(world.alice.uuid)) == 1
    assert count(situation=str(sae.pk)) == 1
    assert count(published="true") == 1 and count(published="false") == 0
    assert count(student="pas-un-uuid") == 0


# --- Liste des étudiants d'une situation ------------------------------------------------


@pytest.mark.api
def test_liste_des_etudiants_a_evaluer(client, world, sae, lead):
    promo = world.promo
    client.force_login(lead)
    uuid = draft(client, world, sae).json()["uuid"]
    rows = client.get(f"{URL}roster/", {"situation": str(sae.pk)}).json()
    states = {r["student"]["uuid"]: r["assessment"] and r["assessment"]["uuid"] for r in rows}
    assert states == {str(world.alice.uuid): uuid, str(promo.bruno.student.uuid): None}
    client.force_login(promo.staff(Role.DIRECTOR))
    assert len(client.get(f"{URL}roster/", {"situation": str(sae.pk)}).json()) == 2
    client.force_login(promo.staff(Role.COMPETENCE_LEAD, ScopeType.COMPETENCE, world.design.pk))
    assert client.get(f"{URL}roster/", {"situation": str(sae.pk)}).status_code == 200
    client.force_login(promo.bruno.student)
    assert client.get(f"{URL}roster/", {"situation": str(sae.pk)}).status_code == 403
    client.force_login(lead)
    assert client.get(f"{URL}roster/", {"situation": "pas-un-uuid"}).status_code == 404
    foreign = Situation.objects.create(
        department=promo.other, kind="sae", origin="institutional", semester=promo.foreign.semester, title="MMI"
    )
    assert client.get(f"{URL}roster/", {"situation": str(foreign.pk)}).status_code == 404


@pytest.mark.api
def test_liste_suit_le_public_et_compte_le_remplissage(client, world, sae, lead):
    promo = world.promo
    proof(world, outcomes=[world.a1])
    Positioning.objects.create(student=world.alice, outcome=world.a1, situation=sae, value="acquired")
    Positioning.objects.create(student=world.alice, outcome=world.a1, situation=sae, value="in_progress")
    Positioning.objects.create(student=world.alice, outcome=world.a2, situation=sae, value="in_progress")
    Positioning.objects.create(student=world.alice, outcome=world.a2, value="acquired")  # global : non compté
    client.force_login(lead)
    rows = {r["student"]["uuid"]: r for r in client.get(f"{URL}roster/", {"situation": str(sae.pk)}).json()}
    alice, bruno = rows[str(world.alice.uuid)], rows[str(promo.bruno.student.uuid)]
    assert alice["groups"] == ["TD1"] and bruno["groups"] == ["TD2"]
    assert (alice["trace_count"], alice["contextualized_count"], alice["proof_count"], alice["positioned_count"]) == (
        1,
        1,
        1,
        2,
    )
    assert alice["last_deposit"] is not None
    assert (bruno["trace_count"], bruno["proof_count"], bruno["positioned_count"], bruno["last_deposit"]) == (
        0,
        0,
        0,
        None,
    )

    # Un public restreint au TD2 : la liste ne montre plus qu'eux.
    sae.audience_groups.set([promo.td2])
    rows = client.get(f"{URL}roster/", {"situation": str(sae.pk)}).json()
    assert [r["student"]["uuid"] for r in rows] == [str(promo.bruno.student.uuid)]
    # Un étudiant ajouté un par un compte aussi.
    sae.audience_students.set([world.alice])
    assert len(client.get(f"{URL}roster/", {"situation": str(sae.pk)}).json()) == 2


@pytest.mark.api
def test_liste_d_une_situation_personnelle(client, world):
    promo = world.promo
    club = Situation.objects.create(
        department=promo.geii, kind="personal", origin="personal", owner=world.alice, title="Club robotique"
    )
    client.force_login(promo.staff(Role.DIRECTOR))
    rows = client.get(f"{URL}roster/", {"situation": str(club.pk)}).json()
    assert [r["student"]["uuid"] for r in rows] == [str(world.alice.uuid)]


# --- Positionnement ----------------------------------------------------------------------


@pytest.mark.api
def test_positionnement_global_et_par_situation(client, world, sae):
    client.force_login(world.alice)
    response = client.post(
        POSITIONINGS, {"outcome": str(world.a1.pk), "value": "in_progress"}, content_type="application/json"
    )
    assert response.status_code == 201, response.content
    assert response.json()["situation"] is None
    response = client.post(
        POSITIONINGS,
        {"outcome": str(world.a1.pk), "value": "acquired", "situation": str(sae.pk)},
        content_type="application/json",
    )
    assert response.status_code == 201, response.content
    outcomes = client.get(f"/api/v1/portfolios/{portfolio(world).pk}/").json()["outcomes"]
    a1 = next(o for o in outcomes if o["code"] == "AC11.01")
    assert (a1["positioning"]["value"], a1["positioning"]["situation"]) == ("acquired", "SAÉ 1.01")
    assert client.get(POSITIONINGS, {"situation": str(sae.pk)}).json()["count"] == 1
    assert client.get(POSITIONINGS, {"outcome": str(world.a1.pk)}).json()["count"] == 2
    assert client.get(POSITIONINGS, {"student": "pas-un-uuid"}).json()["count"] == 0
    uuid = response.json()["uuid"]
    assert client.patch(f"{POSITIONINGS}{uuid}/", {"value": "nacq"}, content_type="application/json").status_code == 405


@pytest.mark.security
@pytest.mark.parametrize("case", ["ac_non_vise", "ac_ferme", "situation_d_un_autre_semestre"])
def test_positionnement_refuse(client, world, sae, case):
    promo = world.promo
    client.force_login(world.alice)
    data: dict[str, Any] = {"outcome": str(world.a1.pk), "value": "acquired", "situation": str(sae.pk)}
    if case == "ac_non_vise":
        data["outcome"] = str(world.b1.pk)
    elif case == "ac_ferme":
        data = {"outcome": str(world.a_level2.pk), "value": "acquired"}
    else:
        s3 = Situation.objects.create(
            department=promo.geii, kind="sae", origin="institutional", semester=promo.s3, title="SAÉ 3.01"
        )
        s3.targeted_outcomes.set([world.a1])
        data["situation"] = str(s3.pk)
    assert client.post(POSITIONINGS, data, content_type="application/json").status_code == 400
    assert not Positioning.objects.exists()


@pytest.mark.security
def test_positionnement_lu_par_qui_suit_l_etudiant(client, world):
    promo = world.promo
    Positioning.objects.create(student=world.alice, outcome=world.a1, value="acquired")
    client.force_login(promo.bruno.student)
    assert client.get(POSITIONINGS).json()["count"] == 0
    response = client.post(
        POSITIONINGS, {"outcome": str(world.a1.pk), "value": "acquired"}, content_type="application/json"
    )
    assert response.status_code == 201  # le sien
    director = promo.staff(Role.DIRECTOR)
    client.force_login(director)
    assert client.get(POSITIONINGS).json()["count"] == 2
    assert client.post(
        POSITIONINGS, {"outcome": str(world.a1.pk), "value": "acquired"}, content_type="application/json"
    ).status_code in (400, 403)


@pytest.mark.unit
def test_publication_concurrente_et_progression(world, sae, lead):
    """La seconde publication d'une même évaluation est refusée ; un axe ne vaut que pour la dernière évaluation de l'AC."""
    from rest_framework.exceptions import ValidationError

    from apps.pae.assessment import publish as do_publish
    from apps.pae.services import outcome_progress

    first = Assessment.objects.create(student=world.alice, situation=sae, created_by=lead)
    first.assessors.set([lead])
    OutcomeAssessment.objects.create(assessment=first, outcome=world.a1, level="acquired")
    OutcomeAssessment.objects.create(assessment=first, outcome=world.a2, level="acquired")
    shared = ImprovementAxis.objects.create(assessment=first, text="commun")
    shared.outcomes.set([world.a1, world.a2])
    do_publish(first, lead, False)
    with pytest.raises(ValidationError):
        do_publish(first, lead, False)
    second = Assessment.objects.create(student=world.alice, situation=sae, created_by=lead)
    second.assessors.set([lead])
    OutcomeAssessment.objects.create(assessment=second, outcome=world.a2, level="exceeded", comment="excellent")
    do_publish(second, lead, False)
    progress = outcome_progress(world.alice.pk, [world.a1.pk, world.a2.pk])
    assert progress[world.a1.pk]["axes"] == ["commun"]
    assert progress[world.a2.pk]["axes"] == []  # l'axe commun appartient à une évaluation dépassée pour AC11.02
    assert [v["level"] for v in progress[world.a2.pk]["validations"]] == ["acquired", "exceeded"]


# --- Divers ------------------------------------------------------------------------------


def test_representations_et_admin(admin_client, world, sae):
    assessment = Assessment.objects.create(student=world.alice, situation=sae, created_by=world.alice)
    line_row = OutcomeAssessment.objects.create(assessment=assessment, outcome=world.a1, level="acquired")
    criterion = CriterionAssessment.objects.create(assessment=assessment, criterion="result", level="nacq")
    axis_row = ImprovementAxis.objects.create(assessment=assessment, text="Chiffrer les contraintes")
    positioning = Positioning.objects.create(student=world.alice, outcome=world.a1, value="acquired")
    alone = Assessment.objects.create(student=world.alice, created_by=world.alice)
    assert str(assessment) == f"{world.alice} · SAÉ 1.01" and str(alone) == str(world.alice)
    assert str(line_row) == "AC11.01 : Acquis"
    assert str(criterion) == "result : Non acquis"
    assert str(axis_row) == "Chiffrer les contraintes"
    assert str(positioning) == f"{world.alice} · AC11.01 : Acquis"
    for url in (
        "/admin/pae/assessment/",
        f"/admin/pae/assessment/{assessment.pk}/change/",
        "/admin/pae/positioning/",
        f"/admin/pae/positioning/{positioning.pk}/change/",
    ):
        assert admin_client.get(url).status_code == 200, url
