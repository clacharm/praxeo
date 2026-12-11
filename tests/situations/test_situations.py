"""Situations institutionnelles et personnelles : modèle, périmètres, API."""

from __future__ import annotations

import datetime

import pytest
from django.db import IntegrityError, transaction

from apps.authz.roles import Role, ScopeType
from apps.authz.scoping import scope_queryset
from apps.organization.models import Enrollment
from apps.referentials.models import Programme
from apps.situations.models import Situation
from tests.factories import (
    EnrollmentFactory,
    GroupFactory,
    LearningOutcomeFactory,
    RoleAssignmentFactory,
    SemesterFactory,
    StudentFactory,
    UserFactory,
)

pytestmark = [pytest.mark.django_db]

URL = "/api/v1/situations/"


def sae(promo, semester=None, kind: str = "sae", title: str = "SAÉ 1.01", **kwargs) -> Situation:
    semester = semester or promo.s1
    return Situation.objects.create(
        department=semester.department, kind=kind, origin="institutional", semester=semester, title=title, **kwargs
    )


def personal(enrollment: Enrollment, **kwargs) -> Situation:
    return Situation.objects.create(
        department=enrollment.semester.department,
        kind="personal",
        origin="personal",
        owner=enrollment.student,
        title="Bénévolat",
        **kwargs,
    )


def outcome(programme: Programme | None = None):
    return LearningOutcomeFactory.create(**({"level__competence__programme": programme} if programme else {}))


def detail(situation: Situation) -> str:
    return f"{URL}{situation.pk}/"


# --- Modèle ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "personal", "origin": "institutional"},  # origine incohérente
        {"kind": "sae", "origin": "personal"},
        {"kind": "sae", "origin": "institutional", "semester": None},  # institutionnelle sans semestre
        {"kind": "sae", "origin": "institutional", "owner": "student"},  # institutionnelle avec étudiant
        {"kind": "personal", "origin": "personal", "owner": None},  # personnelle sans étudiant
        {"kind": "personal", "origin": "personal", "owner": "student", "semester": "s1"},
        {"starts_on": datetime.date(2027, 2, 1), "ends_on": datetime.date(2027, 1, 1)},
    ],
)
def test_contraintes(promo, fields):
    values = {"kind": "sae", "origin": "institutional", "semester": promo.s1, "owner": None, **fields}
    values["owner"] = promo.alice.student if values["owner"] == "student" else values["owner"]
    values["semester"] = promo.s1 if values["semester"] == "s1" else values["semester"]
    with pytest.raises(IntegrityError), transaction.atomic():
        Situation.objects.create(department=promo.geii, title="x", **values)


# --- Périmètres -----------------------------------------------------------------------


@pytest.mark.security
def test_qui_voit_quoi(promo):
    s1_sae, s3_sae = sae(promo), sae(promo, promo.s3)
    foreign_sae = sae(promo, promo.foreign.semester)
    alice_own, bruno_own = personal(promo.alice), personal(promo.bruno)

    def visible(user):
        return set(scope_queryset(user, Situation.objects.all()))

    assert visible(promo.alice.student) == {s1_sae, alice_own}
    assert visible(promo.chloe.student) == {s3_sae}
    assert visible(promo.staff(Role.DIRECTOR)) == {s1_sae, s3_sae, alice_own, bruno_own}
    referent = promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk)
    assert visible(referent) == {s1_sae, s3_sae, alice_own}
    lead = promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s1_sae.pk)
    assert visible(lead) == {s1_sae, s3_sae}
    assert visible(promo.staff(Role.PPP_TEACHER)) == {s1_sae, s3_sae}  # pas les situations personnelles
    assert visible(promo.staff(Role.DIRECTOR, department=promo.other)) == {foreign_sae}
    assert visible(UserFactory.create()) == set()


@pytest.mark.security
def test_etudiant_archive_ne_voit_plus_les_sae(promo):
    s1_sae = sae(promo)
    promo.alice.status = Enrollment.Status.ARCHIVED
    promo.alice.save()
    assert s1_sae not in scope_queryset(promo.alice.student, Situation.objects.all())


# --- API ------------------------------------------------------------------------------


@pytest.mark.api
def test_anonyme_401(client, promo):
    assert client.get(URL).status_code == 401


@pytest.mark.api
def test_creation_situation_personnelle(client, promo):
    ac = outcome(promo.s1.programme)
    client.force_login(promo.alice.student)
    payload = {
        "kind": "personal",
        "title": "Bénévolat au club de robotique",
        "description": "Encadrement d'un atelier.",
        "starts_on": "2026-10-01",
        "ends_on": "2026-12-15",
        "targeted_outcomes": [str(ac.pk)],
    }
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 201, response.json()
    data = response.json()
    assert (data["origin"], data["department"], data["semester"], data["can_edit"]) == ("personal", "GEII", None, True)
    assert data["owner"]["uuid"] == str(promo.alice.student.uuid)
    assert data["outcomes"] == [{"uuid": str(ac.pk), "code": ac.code, "text": ac.text}]
    situation = Situation.objects.get(pk=data["uuid"])
    assert (situation.owner, situation.created_by) == (promo.alice.student, promo.alice.student)


@pytest.mark.api
def test_inscription_la_plus_recente(client, promo):
    s4 = SemesterFactory.create(department=promo.other, number=4)
    EnrollmentFactory.create(student=promo.alice.student, semester=s4)
    client.force_login(promo.alice.student)
    data = client.post(URL, {"kind": "personal", "title": "x"}, content_type="application/json").json()
    assert data["department"] == "MMI"  # S4 de la même année l'emporte sur S1


@pytest.mark.api
@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"kind": "personal", "title": "x", "semester": "s1"}, "semester"),
        ({"kind": "internship", "title": "x"}, "kind"),
        ({"kind": "personal", "title": "x", "starts_on": "2027-02-01", "ends_on": "2027-01-01"}, "ends_on"),
        ({"kind": "personal", "title": "x", "targeted_outcomes": "foreign"}, "targeted_outcomes"),
    ],
)
def test_creation_personnelle_invalide(client, promo, payload, field):
    payload = dict(payload)
    if payload.get("semester") == "s1":
        payload["semester"] = str(promo.s1.pk)
    if payload.get("targeted_outcomes") == "foreign":
        other_programme = Programme.objects.create(code="MMI", version="PN 2027", name="MMI")
        payload["targeted_outcomes"] = [str(outcome(other_programme).pk)]
    client.force_login(promo.alice.student)
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 400
    assert field in response.json()
    assert not Situation.objects.exists()


@pytest.mark.api
def test_personnelle_sans_inscription_refusee(client, promo):
    for user in (UserFactory.create(), StudentFactory.create()):
        client.force_login(user)
        response = client.post(URL, {"kind": "personal", "title": "x"}, content_type="application/json")
        assert response.status_code == 400
        assert "inscription en cours" in str(response.json())


@pytest.mark.api
def test_creation_sae_par_le_directeur(client, promo):
    ac = outcome(promo.s1.programme)
    client.force_login(promo.staff(Role.DIRECTOR))
    payload = {"kind": "sae", "title": "SAÉ 1.01", "semester": str(promo.s1.pk), "targeted_outcomes": [str(ac.pk)]}
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 201, response.json()
    data = response.json()
    assert (data["origin"], data["department"], data["owner"], data["semester_label"]) == (
        "institutional",
        "GEII",
        None,
        "S1 · 2026-2027",
    )


@pytest.mark.api
@pytest.mark.security
@pytest.mark.parametrize("who", ["referent", "student", "foreign_director"])
def test_creation_sae_refusee(client, promo, who):
    user = {
        "referent": lambda: promo.staff(Role.PAE_REFERENT),
        "student": lambda: promo.alice.student,
        "foreign_director": lambda: promo.staff(Role.DIRECTOR, department=promo.other),
    }[who]()
    client.force_login(user)
    response = client.post(
        URL, {"kind": "sae", "title": "x", "semester": str(promo.s1.pk)}, content_type="application/json"
    )
    # Semestre visible mais droit refusé : 403 ; semestre invisible (autre département) : 400.
    assert response.status_code == (400 if who == "foreign_director" else 403)
    assert not Situation.objects.exists()


@pytest.mark.api
def test_sae_sans_semestre(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    response = client.post(URL, {"kind": "sae", "title": "x"}, content_type="application/json")
    assert response.status_code == 400
    assert "semester" in response.json()


@pytest.mark.api
def test_modification_par_le_responsable_de_situation(client, promo):
    situation, other = sae(promo), sae(promo, promo.s3)
    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, situation.pk))
    response = client.patch(detail(situation), {"title": "SAÉ 1.01 bis"}, content_type="application/json")
    assert response.status_code == 200
    assert response.json()["can_edit"] is True
    assert client.patch(detail(other), {"title": "y"}, content_type="application/json").status_code == 403
    assert client.get(detail(other)).json()["can_edit"] is False
    assert client.delete(detail(situation)).status_code == 403


@pytest.mark.api
@pytest.mark.security
def test_deplacement_vers_un_autre_departement_refuse(client, promo):
    situation = sae(promo)
    director = promo.staff(Role.DIRECTOR)
    # Il voit aussi les semestres d'un autre département, où il n'a qu'un rôle d'enseignant.
    RoleAssignmentFactory.create(user=director, role=Role.PPP_TEACHER, department=promo.other)
    client.force_login(director)
    foreign_semester = promo.foreign.semester
    response = client.patch(detail(situation), {"semester": str(foreign_semester.pk)}, content_type="application/json")
    assert response.status_code == 403
    situation.refresh_from_db()
    assert (situation.semester, situation.department) == (promo.s1, promo.geii)


@pytest.mark.api
def test_changement_d_origine_refuse(client, promo):
    own = personal(promo.alice)
    client.force_login(promo.alice.student)
    response = client.patch(detail(own), {"kind": "sae"}, content_type="application/json")
    assert response.status_code == 400
    assert "ne peut pas devenir" in str(response.json())
    response = client.patch(detail(own), {"kind": "internship"}, content_type="application/json")
    assert "pas encore pris en charge" in str(response.json())


@pytest.mark.api
def test_modification_personnelle(client, promo):
    own = personal(promo.alice, starts_on=datetime.date(2026, 10, 1))
    ac = outcome(promo.s1.programme)
    client.force_login(promo.alice.student)
    response = client.patch(
        detail(own), {"kind": "personal", "targeted_outcomes": [str(ac.pk)]}, content_type="application/json"
    )
    assert response.status_code == 200
    assert [o["code"] for o in response.json()["outcomes"]] == [ac.code]
    response = client.patch(detail(own), {"ends_on": "2026-09-01"}, content_type="application/json")
    assert response.status_code == 400
    assert "ends_on" in response.json()


@pytest.mark.api
@pytest.mark.security
def test_situation_personnelle_d_un_autre_etudiant(client, promo):
    bruno_own = personal(promo.bruno)
    client.force_login(promo.alice.student)
    assert client.get(detail(bruno_own)).status_code == 404
    assert client.patch(detail(bruno_own), {"title": "y"}, content_type="application/json").status_code == 404
    # Le directeur la voit mais ne la modifie pas.
    client.force_login(promo.staff(Role.DIRECTOR))
    assert client.get(detail(bruno_own)).status_code == 200
    assert client.patch(detail(bruno_own), {"title": "y"}, content_type="application/json").status_code == 403


@pytest.mark.api
def test_suppression(client, promo):
    own, situation = personal(promo.alice), sae(promo)
    client.force_login(promo.alice.student)
    assert client.delete(detail(own)).status_code == 204
    assert client.delete(detail(situation)).status_code == 403
    client.force_login(promo.staff(Role.DIRECTOR))
    assert client.delete(detail(situation)).status_code == 204
    assert not Situation.objects.exists()


@pytest.mark.api
def test_filtres(client, promo):
    sae(promo)
    sae(promo, promo.s3, kind="project")
    personal(promo.alice)
    client.force_login(promo.staff(Role.DIRECTOR))

    def count(**params):
        return client.get(URL, params).json()["count"]

    assert count() == 3
    assert count(kind="project") == 1
    assert count(origin="personal") == 1
    assert count(semester=str(promo.s1.pk)) == 1
    assert count(semester="pas-un-uuid") == 0
    assert count(student=str(promo.alice.student.uuid)) == 1
    assert count(student=str(promo.bruno.student.uuid)) == 0
    assert count(student="pas-un-uuid") == 0


@pytest.mark.api
def test_semestre_expose_son_referentiel(client, promo):
    client.force_login(promo.alice.student)
    assert client.get("/api/v1/semesters/").json()["results"][0]["programme"] == str(promo.s1.programme.pk)


@pytest.mark.unit
def test_admin(admin_client, promo):
    sae(promo)
    assert admin_client.get("/admin/situations/situation/").status_code == 200


@pytest.mark.unit
def test_regles_sans_objet(promo):
    director = promo.staff(Role.DIRECTOR)
    assert not director.has_perm("situations.change_situation")
    assert not director.has_perm("situations.change_situation", None)


@pytest.mark.unit
def test_serialiseur_sans_requete(promo):
    from apps.situations.serializers import SituationSerializer

    data = SituationSerializer(sae(promo)).data
    assert (data["semester_label"], data["can_edit"]) == ("S1 · 2026-2027", False)


# --- Situations professionnelles du référentiel -----------------------------------------


def test_situation_reliee_a_des_situations_professionnelles(client, promo):
    from apps.referentials.models import Competence, ProfessionalSituation
    from tests.factories import CompetenceFactory

    competence = CompetenceFactory.create(programme=promo.s1.programme)
    family = ProfessionalSituation.objects.create(competence=competence, code="SP1", text="Étude")
    foreign = ProfessionalSituation.objects.create(
        competence=Competence.objects.create(
            programme=Programme.objects.create(code="MMI", version="V", name="x"), number=1
        ),
        code="SP9",
        text="x",
    )
    lead = promo.staff(Role.DIRECTOR)
    client.force_login(lead)
    payload = {
        "kind": "sae",
        "title": "SAÉ 1.02",
        "semester": str(promo.s1.pk),
        "professional_situations": [str(family.pk)],
    }
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 201, response.json()
    assert response.json()["professional_situations"] == [str(family.pk)]
    payload["professional_situations"] = [str(foreign.pk)]
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 400
    assert "situations professionnelles" in response.json()["professional_situations"][0]


# --- Public d'une SAÉ -------------------------------------------------------------------


def visible_to(user) -> set[str]:
    return set(scope_queryset(user, Situation.objects.all()).values_list("title", flat=True))


@pytest.mark.security
def test_public_par_groupe_et_par_etudiant(promo):
    sae(promo, title="Toute la promo")
    by_group = sae(promo, title="TD1")
    by_group.audience_groups.add(promo.td1)
    listed = sae(promo, title="Bruno seul")
    listed.audience_students.add(promo.bruno.student)
    both = sae(promo, title="TD1 et Bruno")
    both.audience_groups.add(promo.td1)
    both.audience_students.add(promo.bruno.student)
    assert visible_to(promo.alice.student) == {"Toute la promo", "TD1", "TD1 et Bruno"}
    assert visible_to(promo.bruno.student) == {"Toute la promo", "Bruno seul", "TD1 et Bruno"}
    assert visible_to(promo.chloe.student) == set()  # S3 : aucune SAÉ du S1
    assert visible_to(promo.staff(Role.DIRECTOR)) == {"Toute la promo", "TD1", "Bruno seul", "TD1 et Bruno"}
    assert scope_queryset(promo.alice.student, Situation.objects.filter(pk=both.pk)).count() == 1  # sans doublon


@pytest.mark.security
def test_inscription_archivee_hors_du_public(promo):
    by_group = sae(promo, title="TD1")
    by_group.audience_groups.add(promo.td1)
    Enrollment.objects.filter(pk=promo.alice.pk).update(status=Enrollment.Status.ARCHIVED)
    assert visible_to(promo.alice.student) == set()


def test_public_choisi_par_l_api(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    payload = {
        "kind": "sae",
        "title": "SAÉ 1.03",
        "semester": str(promo.s1.pk),
        "audience_groups": [str(promo.td1.pk)],
        "audience_students": [str(promo.bruno.student.uuid)],
    }
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 201, response.json()
    data = response.json()
    assert "audience_groups" not in data and "audience_students" not in data
    assert data["audience"] == {
        "groups": [{"uuid": str(promo.td1.pk), "name": "TD1"}],
        "students": [
            {
                "uuid": str(promo.bruno.student.uuid),
                "last_name": promo.bruno.student.last_name,
                "first_name": promo.bruno.student.first_name,
            }
        ],
    }
    # Rien ne change si le public n'est pas renvoyé ; on le vide explicitement.
    url = f"{URL}{data['uuid']}/"
    assert client.patch(url, {"title": "SAÉ 1.03 bis"}, content_type="application/json").json()["audience"]["groups"]
    emptied = client.patch(url, {"audience_groups": [], "audience_students": []}, content_type="application/json")
    assert emptied.json()["audience"] == {"groups": [], "students": []}


def test_public_cache_aux_etudiants(client, promo):
    situation = sae(promo)
    situation.audience_students.add(promo.alice.student)
    client.force_login(promo.alice.student)
    assert client.get(detail(situation)).json()["audience"] is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("audience_groups", lambda p: [str(GroupFactory.create(semester=p.s3).pk)], "n'appartiennent pas au semestre"),
        ("audience_students", lambda p: [str(p.chloe.student.uuid)], "ne sont pas inscrits"),
    ],
)
def test_public_invalide(client, promo, field, value, message):
    client.force_login(promo.staff(Role.DIRECTOR))
    payload = {"kind": "sae", "title": "x", "semester": str(promo.s1.pk), field: value(promo)}
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 400
    assert message in response.json()[field][0]


def test_changer_de_semestre_avec_un_public(client, promo):
    situation = sae(promo)
    situation.audience_groups.add(promo.td1)
    client.force_login(promo.staff(Role.DIRECTOR))
    response = client.patch(detail(situation), {"semester": str(promo.s3.pk)}, content_type="application/json")
    assert response.status_code == 400
    assert "audience_groups" in response.json()


def test_pas_de_public_pour_une_situation_personnelle(client, promo):
    client.force_login(promo.alice.student)
    payload = {"kind": "personal", "title": "x", "audience_students": [str(promo.alice.student.uuid)]}
    response = client.post(URL, payload, content_type="application/json")
    assert response.status_code == 400
    assert "n'a pas de public" in response.json()["audience_groups"][0]
    situation = personal(promo.alice)
    assert client.get(detail(situation)).json()["audience"] is None
