"""API de l'organisation : lecture seule, jamais de NIP, import réservé au directeur."""

from __future__ import annotations

import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.authz.roles import Role, ScopeType
from apps.core.models import User
from apps.organization.models import Enrollment
from tests.factories import ProgrammeFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]

CSV = b"nip;nom;prenom;email;semestre;groupes;parcours\n99100001;Martin;Alice;;1;TD1;\n"


def upload(content: bytes = CSV, **extra):
    data: dict[str, object] = {"file": SimpleUploadedFile("etudiants.csv", content, content_type="text/csv")}
    data.update({"academic_year": "2026-2027", **extra})
    return data


@pytest.mark.security
def test_anonyme_401(client, promo):
    assert client.get("/api/v1/enrollments/").status_code == 401
    assert client.get("/api/v1/semesters/").status_code == 401
    assert client.post("/api/v1/departments/GEII/student-imports", upload()).status_code == 401


def test_liste_des_inscriptions_sans_nip(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    response = client.get("/api/v1/enrollments/", {"semester": str(promo.s1.pk)})
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 2
    first = data["results"][0]
    assert set(first) == {"uuid", "student", "semester", "semester_label", "track", "groups", "status"}
    assert first["semester_label"] == f"S1 · {promo.s1.academic_year}"
    assert set(first["student"]) == {"uuid", "last_name", "first_name", "email"}
    body = json.dumps(data)
    for enrollment in (promo.alice, promo.bruno):
        assert enrollment.student.student_number not in body


def test_filtres(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    promo.bruno.status = Enrollment.Status.ARCHIVED
    promo.bruno.save()
    assert client.get("/api/v1/enrollments/", {"status": "active"}).json()["count"] == 2
    assert client.get("/api/v1/enrollments/", {"semester": "pas-un-uuid"}).json()["count"] == 0
    groups = client.get("/api/v1/enrollments/", {"semester": str(promo.s1.pk)}).json()["results"]
    assert sorted(g for e in groups for g in e["groups"]) == ["TD1", "TD2"]
    alice = client.get("/api/v1/enrollments/", {"student": str(promo.alice.student.uuid)}).json()["results"]
    assert [e["uuid"] for e in alice] == [str(promo.alice.pk)]
    assert client.get("/api/v1/enrollments/", {"student": "pas-un-uuid"}).json()["count"] == 0


def test_semestres_avec_groupes(client, promo):
    client.force_login(promo.alice.student)
    data = client.get("/api/v1/semesters/").json()
    assert data["count"] == 1
    semester = data["results"][0]
    assert (semester["department"], semester["number"], semester["academic_year"]) == ("GEII", 1, "2026-2027")
    assert [g["name"] for g in semester["groups"]] == ["TD1", "TD2"]


@pytest.mark.security
def test_hors_perimetre_404(client, promo):
    client.force_login(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk))
    assert client.get(f"/api/v1/enrollments/{promo.alice.pk}/").status_code == 200
    assert client.get(f"/api/v1/enrollments/{promo.bruno.pk}/").status_code == 404


@pytest.mark.security
def test_aucune_ecriture(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    assert client.post("/api/v1/enrollments/", {}, content_type="application/json").status_code == 405
    assert client.delete(f"/api/v1/enrollments/{promo.alice.pk}/").status_code == 405
    assert client.patch(f"/api/v1/semesters/{promo.s1.pk}/", {}, content_type="application/json").status_code == 405


def test_import_par_le_directeur(client, promo):
    ProgrammeFactory.create()  # GEII PN 2027, déjà créé par les fabriques
    client.force_login(promo.staff(Role.DIRECTOR))
    url = "/api/v1/departments/GEII/student-imports"
    report = client.post(url, upload(dry_run="true")).json()
    assert (report["dry_run"], report["applied"], report["students_created"]) == (True, False, 1)
    assert not User.objects.filter(student_number="99100001").exists()

    report = client.post(url, upload()).json()
    assert (report["applied"], report["enrollments_created"], report["rejected"]) == (True, 1, [])
    assert User.objects.filter(student_number="99100001").exists()


def test_import_lignes_rejetees(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    content = b"nip;nom;prenom;semestre\n99100001;Martin;Alice;9\n"
    report = client.post("/api/v1/departments/GEII/student-imports", upload(content)).json()
    assert report["applied"] is False
    assert report["rejected"] == [{"line": 2, "reasons": ["semestre invalide (1 à 6)"]}]


@pytest.mark.parametrize(
    ("content", "extra", "message"),
    [
        (b"nip;nom\n", {}, "Colonne(s) manquante(s)"),
        (CSV, {"programme_version": "PN 1999"}, "Aucun référentiel GEII PN 1999"),
    ],
)
def test_import_fichier_inutilisable_400(client, promo, content, extra, message):
    client.force_login(promo.staff(Role.DIRECTOR))
    response = client.post("/api/v1/departments/GEII/student-imports", upload(content, **extra))
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_import_annee_invalide_400(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR))
    response = client.post("/api/v1/departments/GEII/student-imports", upload(academic_year="2026"))
    assert response.status_code == 400
    assert "academic_year" in response.json()


def test_import_fichier_trop_gros_400(client, promo, monkeypatch):
    monkeypatch.setattr("apps.organization.api.MAX_BYTES", 10)
    client.force_login(promo.staff(Role.DIRECTOR))
    response = client.post("/api/v1/departments/GEII/student-imports", upload())
    assert response.status_code == 400
    assert "trop volumineux" in response.json()["detail"]


@pytest.mark.security
def test_import_refuse_hors_directeur(client, promo):
    url = "/api/v1/departments/GEII/student-imports"
    client.force_login(promo.staff(Role.PAE_REFERENT))
    assert client.post(url, upload()).status_code == 403
    client.force_login(promo.staff(Role.DIRECTOR, department=promo.other))
    assert client.post(url, upload()).status_code == 404
    assert client.post("/api/v1/departments/INCONNU/student-imports", upload()).status_code == 404
    client.force_login(promo.alice.student)
    assert client.post(url, upload()).status_code == 404
    assert not User.objects.filter(student_number="99100001").exists()
