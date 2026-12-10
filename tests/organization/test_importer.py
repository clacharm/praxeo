"""Import CSV des étudiants : tout ou rien, idempotent, sans donnée réelle."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from apps.core.models import User
from apps.organization.importer import ImportFileError, import_students
from apps.organization.models import AcademicYear, Enrollment, Group, Semester
from tests.factories import (
    DepartmentFactory,
    EnrollmentFactory,
    ProgrammeFactory,
    StudentFactory,
    TrackFactory,
    UserFactory,
)

pytestmark = [pytest.mark.django_db, pytest.mark.unit]

EXAMPLE = Path(__file__).resolve().parents[2] / "docs" / "exemples" / "etudiants.csv"
HEADER = "nip;nom;prenom;email;semestre;groupes;parcours\n"


@pytest.fixture
def geii():
    department = DepartmentFactory.create(code="GEII")
    programme = ProgrammeFactory.create()
    for code in ("ESE", "EGE", "ARI"):
        TrackFactory.create(programme=programme, code=code)
    return department


def run(department, text: str, **kwargs):
    return import_students(text.encode(), department, "2026-2027", **kwargs)


def test_import_du_fichier_exemple(geii):
    report = run(geii, EXAMPLE.read_text(encoding="utf-8"))
    assert report.applied and not report.rejected
    assert (report.rows, report.students_created, report.enrollments_created) == (6, 6, 6)
    assert report.semesters_created == 3
    assert report.groups_created == 9
    alice = User.objects.get(student_number="99000001")
    assert (alice.username, alice.last_name, alice.first_name) == ("p99000001", "Martin", "Alice")
    assert not alice.has_usable_password()
    david = Enrollment.objects.get(student__student_number="99000004")
    assert david.track is not None and david.track.code == "ESE"
    assert sorted(g.name for g in david.groups.all()) == ["TD1", "TP1A"]
    assert Group.objects.get(semester__number=1, name="TP1A").kind == Group.Kind.TP
    year = AcademicYear.objects.get()
    assert (year.start.isoformat(), year.end.isoformat()) == ("2026-09-01", "2027-08-31")


def test_second_import_identique_sans_effet(geii):
    text = EXAMPLE.read_text(encoding="utf-8")
    run(geii, text)
    report = run(geii, text)
    assert (report.students_created, report.students_updated, report.enrollments_created) == (0, 0, 0)
    assert (report.enrollments_updated, report.enrollments_unchanged) == (0, 6)
    assert (report.semesters_created, report.groups_created) == (0, 0)
    assert User.objects.count() == 6


def test_mise_a_jour_du_nom_des_groupes_et_du_parcours(geii):
    run(geii, HEADER + "99000004;Leroy;David;d@example.org;3;TD1;ESE\n")
    report = run(geii, HEADER + "99000004;Leroy-Blanc;David;;3;TD2;EGE\n")
    assert (report.students_updated, report.enrollments_updated) == (1, 1)
    david = User.objects.get(student_number="99000004")
    assert david.last_name == "Leroy-Blanc"
    assert david.email == "d@example.org"  # une colonne vide n'efface pas l'adresse
    enrollment = david.enrollments.get()
    assert enrollment.track is not None and enrollment.track.code == "EGE"
    assert [g.name for g in enrollment.groups.all()] == ["TD2"]


def test_changement_de_groupes_seul(geii):
    run(geii, HEADER + "99000001;Martin;Alice;;1;TD1;\n")
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;TD1|TP1A;\n")
    assert report.enrollments_updated == 1


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        ("12ab;Martin;Alice;;1;;", "NIP invalide"),
        ("99000001;;Alice;;1;;", "nom manquant"),
        ("99000001;Martin;;;1;;", "prénom manquant"),
        ("99000001;Martin;Alice;pas-une-adresse;1;;", "e-mail invalide"),
        ("99000001;Martin;Alice;;7;;", "semestre invalide"),
        ("99000001;Martin;Alice;;1;;XYZ", "parcours inconnu « XYZ »"),
        ("99000001;Martin;Alice;;1;" + "G" * 51 + ";", "nom de groupe trop long"),
        ("99000001;Martin;Alice;;1", "5 colonnes au lieu de 7"),
    ],
)
def test_ligne_invalide_rien_n_est_ecrit(geii, line, reason):
    report = run(geii, HEADER + "99000009;Petit;Chloé;;1;TD1;\n" + line + "\n")
    assert not report.applied
    assert len(report.rejected) == 1
    assert report.rejected[0].line == 3
    assert any(reason in r for r in report.rejected[0].reasons)
    assert "99000001" not in str(report)  # le rapport ne cite pas le NIP
    assert not User.objects.exists()
    assert not Semester.objects.exists()


def test_doublon_dans_le_fichier(geii):
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n99000001;Martin;Alice;;1;;\n")
    assert [r.line for r in report.rejected] == [3]
    assert "déjà inscrit à ce semestre ligne 2" in report.rejected[0].reasons[0]


def test_meme_nip_identite_differente(geii):
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n99000001;Martin;Alicia;;2;;\n")
    assert [r.line for r in report.rejected] == [3]
    assert "différent de la ligne 2" in report.rejected[0].reasons[0]


def test_meme_etudiant_deux_semestres(geii):
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n99000001;Martin;Alice;;2;;\n")
    assert (report.students_created, report.enrollments_created) == (1, 2)


def test_identifiant_deja_pris(geii):
    UserFactory.create(username="p99000001")
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n")
    assert "identifiant p99000001 déjà utilisé" in report.rejected[0].reasons[0]


def test_simulation_sans_ecriture(geii):
    report = run(geii, EXAMPLE.read_text(encoding="utf-8"), dry_run=True)
    assert report.dry_run and not report.applied
    assert report.students_created == 6
    assert str(report).startswith("Simulation")
    assert not User.objects.exists()
    assert not AcademicYear.objects.exists()


def test_archivage_des_absents_puis_reactivation(geii):
    run(geii, HEADER + "99000001;Martin;Alice;;1;;\n99000002;Durand;Bruno;;1;;\n99000003;Petit;Chloé;;3;;\n")
    manual = EnrollmentFactory.create(
        student=StudentFactory.create(student_number="99900001"),
        semester=Semester.objects.get(number=1),
        source=Enrollment.Origin.MANUAL,
    )  # saisie à la main : jamais archivée par l'import
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n", archive_missing=True)
    assert report.enrollments_archived == 1  # Bruno ; Chloé (S3, absent du fichier) n'est pas touchée
    statuses = dict(Enrollment.objects.values_list("student__student_number", "status"))
    assert statuses["99000002"] == Enrollment.Status.ARCHIVED
    assert statuses["99000003"] == Enrollment.Status.ACTIVE
    manual.refresh_from_db()
    assert manual.status == Enrollment.Status.ACTIVE

    report = run(geii, HEADER + "99000002;Durand;Bruno;;1;;\n")
    assert report.enrollments_updated == 1
    assert Enrollment.objects.get(student__student_number="99000002").status == Enrollment.Status.ACTIVE


def test_sans_archivage_par_defaut(geii):
    run(geii, HEADER + "99000001;Martin;Alice;;1;;\n99000002;Durand;Bruno;;1;;\n")
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n")
    assert report.enrollments_archived == 0
    assert not Enrollment.objects.filter(status=Enrollment.Status.ARCHIVED).exists()


def test_separateur_virgule_bom_et_entetes_accentues(geii):
    text = "﻿NIP,Nom,Prénom,E-mail,Semestre\n99000001,Martin,Alice,a@example.org,S1\n\n"
    report = run(geii, text)
    assert report.students_created == 1
    assert Semester.objects.get().number == 1


def test_fichier_cp1252(geii):
    data = (HEADER + "99000001;Lefèvre;Zoé;;1;;\n").encode("cp1252")
    import_students(data, geii, "2026-2027")
    assert User.objects.get().last_name == "Lefèvre"


def test_groupes_entre_guillemets_avec_virgule(geii):
    text = 'nip,nom,prenom,semestre,groupes\n99000001,Martin,Alice,1,"TD1,TP1A"\n'
    run(geii, text)
    assert Group.objects.count() == 2


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "vide"),
        ("nip;nom\n99000001;Martin\n", r"Colonne\(s\) manquante\(s\) : prenom, semestre"),
    ],
)
def test_fichier_inutilisable(geii, text, message):
    with pytest.raises(ImportFileError, match=message):
        run(geii, text)


def test_trop_de_lignes(geii, monkeypatch):
    monkeypatch.setattr("apps.organization.importer.MAX_ROWS", 2)
    with pytest.raises(ImportFileError, match="Trop de lignes"):
        run(geii, HEADER + "".join(f"9900000{i};N;P;;1;;\n" for i in range(3)))


def test_fichier_trop_gros(geii, monkeypatch):
    monkeypatch.setattr("apps.organization.importer.MAX_BYTES", 10)
    with pytest.raises(ImportFileError, match="trop volumineux"):
        run(geii, HEADER)


@pytest.mark.parametrize("label", ["2026", "2026-2028", "26-27"])
def test_annee_invalide(geii, label):
    with pytest.raises(ImportFileError, match="Année universitaire invalide"):
        import_students(HEADER.encode(), geii, label)


def test_referentiel_absent_ou_ambigu(geii):
    other = DepartmentFactory.create(code="MMI")
    with pytest.raises(ImportFileError, match="Aucun référentiel MMI"):
        run(other, HEADER)
    ProgrammeFactory.create(version="PN 2022")
    with pytest.raises(ImportFileError, match="précisez la version"):
        run(geii, HEADER)
    report = run(geii, HEADER + "99000001;Martin;Alice;;1;;\n", programme_version="PN 2022")
    assert Semester.objects.get().programme.version == "PN 2022"
    assert report.applied


def test_commande(geii, capsys):
    call_command("import_students", str(EXAMPLE), departement="GEII", annee="2026-2027")
    assert "6 créé(s)" in capsys.readouterr().out
    assert Enrollment.objects.count() == 6


def test_commande_simulation_et_archivage(geii, capsys):
    call_command(
        "import_students", str(EXAMPLE), departement="GEII", annee="2026-2027", simulation=True, archiver_absents=True
    )
    assert "Simulation" in capsys.readouterr().out
    assert not Enrollment.objects.exists()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"departement": "XXX", "annee": "2026-2027"}, "Département inconnu"),
        ({"departement": "GEII", "annee": "2026"}, "Année universitaire invalide"),
    ],
)
def test_commande_erreurs(geii, kwargs, message):
    with pytest.raises(CommandError, match=message):
        call_command("import_students", str(EXAMPLE), **kwargs)


def test_commande_fichier_absent(geii, tmp_path):
    with pytest.raises(CommandError, match="Lecture impossible"):
        call_command("import_students", str(tmp_path / "absent.csv"), departement="GEII", annee="2026-2027")


def test_commande_lignes_rejetees(geii, tmp_path):
    path = tmp_path / "mauvais.csv"
    path.write_text(HEADER + "12;Martin;Alice;;1;;\n", encoding="utf-8")
    with pytest.raises(CommandError, match="ligne 2 : NIP invalide"):
        call_command("import_students", str(path), departement="GEII", annee="2026-2027")
