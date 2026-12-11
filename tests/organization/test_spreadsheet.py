"""Import des étudiants depuis un classeur Excel, et modèle à télécharger."""

from __future__ import annotations

import io
import zipfile

import openpyxl
import openpyxl.xml
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.authz.roles import Role, ScopeType
from apps.core.models import User
from apps.organization.importer import ImportFileError, import_students
from apps.organization.models import Enrollment
from apps.referentials.models import Track
from tests.factories import DepartmentFactory, ProgrammeFactory, TrackFactory

pytestmark = pytest.mark.django_db

HEADER = ["nip", "nom", "prenom", "email", "semestre", "groupes", "parcours"]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def workbook(*rows: list[object], header: list[object] | None = None) -> bytes:
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.append(header or HEADER)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def geii():
    department = DepartmentFactory.create(code="GEII")
    programme = ProgrammeFactory.create()
    for code in ("ESE", "EGE", "ARI"):
        TrackFactory.create(programme=programme, code=code)
    return department


@pytest.mark.unit
def test_xml_lu_avec_defusedxml():
    """Les classeurs envoyés sont lus sans entités externes ni expansion (dépendance defusedxml)."""
    assert openpyxl.xml.DEFUSEDXML is True


def test_import_excel(geii):
    data = workbook(
        [99000201, "Lambert", "Nathan", "nathan.lambert@example.org", 3, "TD3, TP3A", "ese"],
        ["99000202", "Girard", "Chloé", None, "S1", "TD1"],  # cellules vides à droite
        [None, None, None],  # ligne vide : ignorée
        [99000203.0, "Faure", "Hugo", None, 1.0],  # 99000203.0 : relu comme un entier
    )
    report = import_students(data, geii, "2026-2027")
    assert report.applied and not report.rejected, report
    assert report.rows == 3
    assert User.objects.filter(student_number="99000203").exists()
    nathan = User.objects.get(student_number="99000201")  # nombre lu comme texte, sans « .0 »
    enrollment = Enrollment.objects.get(student=nathan)
    assert (enrollment.semester.number, enrollment.track.code if enrollment.track else None) == (3, "ESE")
    assert sorted(g.name for g in enrollment.groups.all()) == ["TD3", "TP3A"]
    assert Enrollment.objects.get(student__student_number="99000202").semester.number == 1


def test_lignes_rejetees_avec_leur_numero(geii):
    data = workbook(
        ["99000201", "Lambert", "Nathan", "", 3, "", "XYZ"],
        ["12", "", "Chloé", "pas-un-mail", 9],
        ["99000203", "Faure", "Hugo", "", 1, "", "", "en trop"],
    )
    report = import_students(data, geii, "2026-2027")
    assert not report.applied
    assert [(r.line, r.reasons) for r in report.rejected] == [
        (2, ["parcours inconnu « XYZ »"]),
        (3, ["NIP invalide (4 à 20 chiffres)", "nom manquant", "e-mail invalide", "semestre invalide (1 à 6)"]),
        (4, ["8 colonnes au lieu de 7"]),
    ]
    assert not User.objects.exists()


def test_dates_et_en_tetes_accentues(geii):
    import datetime

    data = workbook(
        ["99000201", "Lambert", "Nathan", datetime.date(2026, 9, 1), 1, "", ""],
        header=["NIP", "Nom", "Prénom", "E-mail", "Semestre", "Groupes", "Parcours"],
    )
    report = import_students(data, geii, "2026-2027", dry_run=True)
    assert [r.reasons for r in report.rejected] == [["e-mail invalide"]]  # la date est lue « 01/09/2026 »


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"PK\x03\x04pas une archive", "Classeur Excel illisible"),
        (None, "Classeur Excel illisible"),  # archive ZIP valide, mais pas un classeur
        (workbook(header=["nom", "prenom"]), "Colonne(s) manquante(s) : nip, semestre."),
    ],
)
def test_classeur_inutilisable(geii, data, message):
    if data is None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("bonjour.txt", "bonjour")
        data = buffer.getvalue()
    with pytest.raises(ImportFileError, match=message.replace("(", r"\(").replace(")", r"\)")):
        import_students(data, geii, "2026-2027")


def test_classeur_vide(geii):
    book = openpyxl.Workbook()
    buffer = io.BytesIO()
    book.save(buffer)
    with pytest.raises(ImportFileError, match="Le fichier est vide"):
        import_students(buffer.getvalue(), geii, "2026-2027")


def test_trop_de_lignes(geii, monkeypatch):
    monkeypatch.setattr("apps.organization.spreadsheet.MAX_SHEET_ROWS", 2)
    data = workbook(["99000201", "A", "B", "", 1], ["99000202", "C", "D", "", 1])
    with pytest.raises(ImportFileError, match="Trop de lignes"):
        import_students(data, geii, "2026-2027")


def test_classeur_trop_gros(geii, monkeypatch):
    monkeypatch.setattr("apps.organization.importer.MAX_BYTES", 10)
    with pytest.raises(ImportFileError, match="trop volumineux"):
        import_students(workbook(), geii, "2026-2027")


# --- API ----------------------------------------------------------------------------------------


def test_import_excel_par_l_api(client, promo):
    client.force_login(promo.staff(Role.DIRECTOR, ScopeType.DEPARTMENT))
    data = workbook(["99100001", "Martin", "Alice", "", 1, "TD1", ""])
    payload = {"file": SimpleUploadedFile("etudiants.xlsx", data), "academic_year": "2026-2027", "dry_run": "false"}
    report = client.post("/api/v1/departments/GEII/student-imports", payload).json()
    assert report["applied"] is True and report["students_created"] == 1


def test_modele_a_telecharger(client, promo):
    url = "/api/v1/departments/GEII/student-imports/template"
    assert client.get(url).status_code == 401
    client.force_login(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk))
    assert client.get(url).status_code == 403
    client.force_login(promo.staff(Role.DIRECTOR, ScopeType.DEPARTMENT))
    assert client.get("/api/v1/departments/INCONNU/student-imports/template").status_code == 404

    response = client.get(url)
    assert response.status_code == 200
    assert response["Content-Type"] == XLSX
    assert response["Content-Disposition"] == 'attachment; filename="modele-import-etudiants-GEII.xlsx"'
    book = openpyxl.load_workbook(io.BytesIO(response.content))
    rows = list(book["Étudiants"].iter_rows(values_only=True))
    assert list(rows[0]) == HEADER
    assert len(rows) == 3  # en-tête et deux exemples factices
    aide = [r[0] for r in book["Aide"].iter_rows(values_only=True)]
    assert {"nip", "parcours"} <= set(aide)
    assert [t.code for t in Track.objects.filter(programme__code="GEII").order_by("code")] == [
        code for code in aide[aide.index("Parcours") + 1 :] if code
    ]


def test_modele_sans_referentiel(client, promo):
    ProgrammeFactory.create(code="GEII", version="autre")  # deux référentiels : pas de liste de parcours
    client.force_login(promo.staff(Role.DIRECTOR, ScopeType.DEPARTMENT))
    response = client.get("/api/v1/departments/GEII/student-imports/template")
    book = openpyxl.load_workbook(io.BytesIO(response.content))
    aide = [r[0] for r in book["Aide"].iter_rows(values_only=True)]
    assert aide[aide.index("Parcours") + 1 :] == [None, None]


def test_le_modele_rempli_s_importe(geii):
    from apps.organization.spreadsheet import template
    from apps.referentials.models import Programme

    data = template(Programme.objects.get())
    report = import_students(data, geii, "2026-2027", dry_run=True)
    assert not report.rejected and report.rows == 2  # les exemples sont valides tels quels
