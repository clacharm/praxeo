"""Saisie du référentiel dans le site par l'administrateur : droits, ajouts locaux, corrections, suppressions."""

from __future__ import annotations

import datetime

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.authz.roles import Role
from apps.pae.models import Portfolio
from apps.referentials.editing import administers_referential, programme_of, usages
from apps.referentials.loader import ReferentialError, load_referential
from apps.referentials.models import (
    Competence,
    EssentialComponent,
    LearningOutcome,
    Level,
    ProfessionalSituation,
    Source,
    Track,
)
from apps.situations.models import Situation
from tests.factories import (
    DepartmentFactory,
    ProgrammeFactory,
    RoleAssignmentFactory,
    SemesterFactory,
    StudentFactory,
    UserFactory,
)

from .conftest import GEII

pytestmark = [pytest.mark.django_db, pytest.mark.api]

API = "/api/v1/referential"


@pytest.fixture
def admin(geii):
    return RoleAssignmentFactory.create(role=Role.ADMIN, department=DepartmentFactory.create(code="GEII")).user


def post(client, kind: str, payload: dict):
    return client.post(f"{API}/{kind}/", payload, content_type="application/json")


def patch(client, kind: str, pk, payload: dict):
    return client.patch(f"{API}/{kind}/{pk}/", payload, content_type="application/json")


def delete(client, kind: str, pk):
    return client.delete(f"{API}/{kind}/{pk}/")


def concevoir() -> Competence:
    return Competence.objects.get(short_name="Concevoir")


def local_competence(geii) -> Competence:
    return Competence.objects.create(programme=geii, number=9, short_name="Locale", name="X", source=Source.LOCAL)


# --- Qui administre ----------------------------------------------------------------------


@pytest.mark.security
def test_administrateur_du_referentiel(geii, admin):
    today = datetime.date.today()
    expired = RoleAssignmentFactory.create(
        role=Role.ADMIN, department=DepartmentFactory.create(code="GEII"), valid_to=today - datetime.timedelta(days=1)
    ).user
    other = RoleAssignmentFactory.create(role=Role.ADMIN, department=DepartmentFactory.create(code="MMI")).user
    director = RoleAssignmentFactory.create(role=Role.DIRECTOR, department=DepartmentFactory.create(code="GEII")).user
    ac = LearningOutcome.objects.get(code="AC11.01")
    assert administers_referential(admin, ac)
    assert administers_referential(UserFactory.create(is_superuser=True), ac)
    for user in (expired, other, director, StudentFactory.create()):
        assert not administers_referential(user, ac)
    assert not administers_referential(admin, object())  # pas un élément du référentiel
    assert not administers_referential(AnonymousUser(), ac)


def test_referentiel_de_chaque_element(geii):
    c = concevoir()
    level = c.levels.first()
    assert level is not None
    for obj in (
        geii,
        Track.objects.first(),
        c,
        level,
        level.outcomes.first(),
        c.components.first(),
        ProfessionalSituation.objects.create(competence=c, code="SP1", text="x"),
    ):
        assert programme_of(obj) == geii
    assert programme_of(object()) is None


def test_peut_modifier(client, geii, admin):
    client.force_login(admin)
    assert client.get(f"/api/v1/programmes/{geii.uuid}/").json()["can_edit"] is True


# --- Ajouts --------------------------------------------------------------------------


def test_ajouts_locaux(client, geii, admin):
    client.force_login(admin)
    c = concevoir()
    level = c.levels.get(number=1)
    track = post(client, "tracks", {"programme": str(geii.pk), "code": "MEC", "name": "Mécatronique"})
    assert track.status_code == 201, track.json()
    assert track.json()["source"] == "local"
    competence = post(
        client,
        "competences",
        {"programme": str(geii.pk), "track": track.json()["uuid"], "number": 4, "short_name": "Animer", "name": "y"},
    )
    assert competence.status_code == 201, competence.json()
    new_level = post(client, "levels", {"competence": competence.json()["uuid"], "number": 2, "name": "Débutant"})
    assert new_level.status_code == 201, new_level.json()
    ac = post(client, "outcomes", {"level": str(level.pk), "code": "AC11.04", "text": "Documenter"})
    assert ac.status_code == 201, ac.json()
    assert ac.json()["order"] == 4  # après les trois AC nationaux
    ce = post(client, "components", {"competence": str(c.pk), "code": "CE1.04", "text": "En sécurité"})
    assert ce.status_code == 201, ce.json()
    sp = post(client, "professional-situations", {"competence": str(c.pk), "code": "SP1.1", "text": "Étude"})
    assert sp.status_code == 201, sp.json()
    assert sp.json()["order"] == 1
    assert [
        sp["code"]
        for sp in client.get(f"/api/v1/programmes/{geii.uuid}/").json()["competences"][0]["professional_situations"]
    ] == ["SP1.1"]
    assert Track.objects.get(code="MEC").competences.get().source == Source.LOCAL
    assert {
        o.source for o in (LearningOutcome.objects.get(code="AC11.04"), EssentialComponent.objects.get(code="CE1.04"))
    } == {Source.LOCAL}


@pytest.mark.security
@pytest.mark.parametrize("who", ["director", "other_admin", "student"])
def test_ajout_refuse(client, geii, who):
    user = {
        "director": lambda: (
            RoleAssignmentFactory.create(role=Role.DIRECTOR, department=DepartmentFactory.create(code="GEII")).user
        ),
        "other_admin": lambda: (
            RoleAssignmentFactory.create(role=Role.ADMIN, department=DepartmentFactory.create(code="MMI")).user
        ),
        "student": StudentFactory.create,
    }[who]()
    client.force_login(user)
    response = post(
        client, "outcomes", {"level": str(concevoir().levels.get(number=1).pk), "code": "AC99", "text": "x"}
    )
    assert response.status_code == 403
    assert not LearningOutcome.objects.filter(code="AC99").exists()  # création annulée


@pytest.mark.security
def test_anonyme(client, geii):
    assert post(client, "tracks", {}).status_code == 401


@pytest.mark.parametrize(
    ("kind", "payload", "field", "message"),
    [
        ("tracks", lambda g, c: {"programme": str(g.pk), "code": "ESE", "name": "x"}, "code", "existe déjà"),
        (
            "competences",
            lambda g, c: {"programme": str(g.pk), "number": 1, "short_name": "x", "name": "y"},
            "number",
            "existe déjà",
        ),
        ("levels", lambda g, c: {"competence": str(c.pk), "number": 1}, "number", "existe déjà"),
        ("levels", lambda g, c: {"competence": str(c.pk), "number": 4}, "number", ""),
        (
            "outcomes",
            lambda g, c: {"level": str(c.levels.first().pk), "code": "AC11.01", "text": "x"},
            "code",
            "existe déjà",
        ),
        ("components", lambda g, c: {"competence": str(c.pk), "code": "CE1.01", "text": "x"}, "code", "existe déjà"),
    ],
)
def test_ajout_invalide(client, geii, admin, kind, payload, field, message):
    client.force_login(admin)
    response = post(client, kind, payload(geii, concevoir()))
    assert response.status_code == 400
    assert message in response.json()[field][0]


def test_parcours_d_un_autre_referentiel(client, geii, admin):
    client.force_login(admin)
    foreign = Track.objects.create(programme=ProgrammeFactory.create(code="MMI"), code="X", name="x")
    payload = {"programme": str(geii.pk), "track": str(foreign.pk), "number": 7, "short_name": "x", "name": "y"}
    response = post(client, "competences", payload)
    assert response.status_code == 400
    assert "n'appartient pas" in response.json()["track"][0]


def test_meme_numero_dans_un_autre_parcours(client, geii, admin):
    client.force_login(admin)
    payload = {
        "programme": str(geii.pk),
        "track": str(Track.objects.get(code="ARI").pk),
        "number": 1,
        "short_name": "x",
        "name": "y",
    }
    assert post(client, "competences", payload).status_code == 201  # « 1 » n'existe que dans le tronc commun


# --- Corrections ---------------------------------------------------------------------


def test_correction_d_un_element_national(client, geii, admin):
    client.force_login(admin)
    ac = LearningOutcome.objects.get(code="AC11.01")
    response = patch(
        client,
        "outcomes",
        ac.pk,
        {"text": "Texte corrigé", "level": str(Level.objects.get(competence__short_name="Vérifier", number=1).pk)},
    )
    assert response.status_code == 200, response.json()
    ac.refresh_from_db()
    assert (ac.text, ac.source, ac.level.competence.short_name) == ("Texte corrigé", Source.PN2027, "Concevoir")
    response = patch(client, "outcomes", ac.pk, {"code": "AC11.09"})
    assert response.status_code == 400
    assert "repère d'un élément national" in response.json()["code"][0]
    assert (
        patch(client, "competences", concevoir().pk, {"number": 1, "name": "Concevoir un système"}).status_code == 200
    )


def test_correction_d_un_ajout_local(client, geii, admin):
    client.force_login(admin)
    c = local_competence(geii)
    assert patch(client, "competences", c.pk, {"number": 8}).status_code == 200
    assert patch(client, "competences", c.pk, {"number": 2}).status_code == 400  # « 2 » existe déjà
    c.refresh_from_db()
    assert c.number == 8


@pytest.mark.security
def test_correction_refusee(client, geii):
    client.force_login(
        RoleAssignmentFactory.create(role=Role.DIRECTOR, department=DepartmentFactory.create(code="GEII")).user
    )
    assert patch(client, "competences", concevoir().pk, {"name": "x"}).status_code == 403


# --- Suppressions --------------------------------------------------------------------


def test_suppression_d_un_ajout_local(client, geii, admin):
    client.force_login(admin)
    c = local_competence(geii)
    level = Level.objects.create(competence=c, number=1, source=Source.LOCAL)
    LearningOutcome.objects.create(level=level, code="ACL", text="x", source=Source.LOCAL)
    assert usages(c) == []
    assert delete(client, "competences", c.pk).status_code == 204
    assert not LearningOutcome.objects.filter(code="ACL").exists()


def test_element_national_non_supprimable(client, geii, admin):
    client.force_login(admin)
    response = delete(client, "outcomes", LearningOutcome.objects.get(code="AC11.01").pk)
    assert response.status_code == 400
    assert "ne se supprime pas" in response.json()["detail"]


def test_ajout_relie_non_supprimable(client, geii, admin):
    client.force_login(admin)
    c = local_competence(geii)
    level = Level.objects.create(competence=c, number=1, source=Source.LOCAL)
    ac = LearningOutcome.objects.create(level=level, code="ACL", text="x", source=Source.LOCAL)
    sp = ProfessionalSituation.objects.create(competence=c, code="SP", text="x", source=Source.LOCAL)
    semester = SemesterFactory.create(programme=geii)
    situation = Situation.objects.create(
        department=semester.department, kind="sae", origin="institutional", semester=semester, title="SAÉ"
    )
    situation.targeted_outcomes.add(ac)
    situation.professional_situations.add(sp)
    response = delete(client, "competences", c.pk)  # l'AC est relié par la compétence qui le contient
    assert response.status_code == 409
    assert "situations" in response.json()["detail"]
    assert delete(client, "professional-situations", sp.pk).status_code == 409
    Portfolio.objects.create(student=StudentFactory.create(), competence=c)  # lien protégé
    assert usages(c) == ["PAÉ"]  # lien protégé : seul le blocage est signalé
    assert Competence.objects.filter(pk=c.pk).exists()


@pytest.mark.security
def test_suppression_refusee(client, geii):
    client.force_login(StudentFactory.create())
    c = local_competence(geii)
    assert delete(client, "competences", c.pk).status_code == 403


# --- Import national -----------------------------------------------------------------


def test_import_preserve_les_ajouts_locaux(geii):
    level = Level.objects.get(competence__short_name="Concevoir", number=1)
    LearningOutcome.objects.create(level=level, code="AC11.09", text="Local", order=9, source=Source.LOCAL)
    load_referential(GEII)
    assert LearningOutcome.objects.get(code="AC11.09").text == "Local"


@pytest.mark.parametrize(
    "make_local",
    [
        lambda g: Track.objects.filter(code="ESE").update(source=Source.LOCAL),
        lambda g: Competence.objects.filter(short_name="Concevoir").update(source=Source.LOCAL),
        lambda g: Level.objects.filter(competence__short_name="Maintenir", number=2).update(source=Source.LOCAL),
        lambda g: LearningOutcome.objects.filter(code="AC11.01").update(source=Source.LOCAL, text="Local"),
        lambda g: EssentialComponent.objects.filter(code="CE1.01").update(source=Source.LOCAL),
    ],
)
def test_import_en_conflit_avec_un_ajout_local(geii, make_local):
    make_local(geii)
    with pytest.raises(ReferentialError, match="ajouté"):
        load_referential(GEII)


def test_import_des_situations_professionnelles(tmp_path, db):
    path = tmp_path / "ref.yaml"
    path.write_text(
        "programme: {code: X, version: V, name: Y}\n"
        "competences:\n"
        "  - number: 1\n    short_name: A\n    name: B\n    levels: []\n"
        "    professional_situations:\n      - {code: SP1, text: Étude}\n      - {code: SP2, text: Réalisation}\n",
        encoding="utf-8",
    )
    report = load_referential(path)
    assert report.created["situation professionnelle"] == 2
    assert list(ProfessionalSituation.objects.values_list("code", "order")) == [("SP1", 1), ("SP2", 2)]
    assert str(ProfessionalSituation.objects.first()) == "SP1"
    ProfessionalSituation.objects.filter(code="SP2").update(source=Source.LOCAL)
    with pytest.raises(ReferentialError, match="situation professionnelle"):
        load_referential(path)
