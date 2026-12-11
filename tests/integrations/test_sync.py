"""Synchronisation ScoDoc : comptes, semestres, parcours, groupes, inscriptions ; idempotente ; rapport."""

from __future__ import annotations

import datetime
import json

import httpx
import pytest
from django.utils import timezone

from apps.core.models import User
from apps.integrations.models import SyncRun
from apps.integrations.scodoc.client import ScoDocError
from apps.integrations.scodoc.sync import (
    SyncAlreadyRunning,
    email_of,
    groups_of,
    start_run,
    start_year_of,
    sync_connector,
    track_of,
)
from apps.organization.models import Enrollment, Group, Semester
from apps.referentials.models import Track
from tests.factories import EnrollmentFactory, SemesterFactory, StudentFactory

pytestmark = pytest.mark.django_db


def enrollment(nip: str, number: int = 1) -> Enrollment:
    return Enrollment.objects.select_related("track").get(student__student_number=nip, semester__number=number)


# --- Lecture des réponses -----------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    ("fs", "year"),
    [
        ({"date_debut_iso": "2026-09-01"}, 2026),
        ({"date_debut_iso": "2027-01-25"}, 2026),  # semestre pair, commencé en janvier
        ({"date_debut": "01/08/2026"}, 2026),
        ({"annee_scolaire": 2025}, 2025),
    ],
)
def test_annee_du_formsemestre(fs, year):
    assert start_year_of(fs) == year


@pytest.mark.unit
def test_annee_illisible():
    with pytest.raises(ScoDocError, match="date de début"):
        start_year_of({"id": 9, "date_debut_iso": "bientôt"})


@pytest.mark.unit
def test_parcours_du_formsemestre():
    known = {"ARI", "ESE", "AII"}
    assert track_of({"parcours": [{"code": "ese"}]}, known) == "ESE"
    assert track_of({"parcours": [{}, {}], "titre": "BUT GEII AII"}, known) == "AII"
    assert track_of({"parcours": [{"code": "EME"}, {"code": "TEM"}], "titre": "BUT GEII EME"}, set()) == "EME"
    assert track_of({"parcours": ["bruit"], "titre": "SEMESTRE 1"}, {"EME"}) == ""  # « EME » n'est pas un mot du titre


@pytest.mark.unit
def test_groupes_et_email():
    student = {
        "groups": [
            {"partition_name": None, "group_name": ""},
            {"partition_name": "TD", "group_name": "G31"},
            {"partition_name": "TP", "group_name": "G31A"},
            {"partition_name": "Autre", "group_name": "TP9"},
            {"partition_name": "Statut", "group_name": "DEM"},
            "bruit",
        ]
    }
    assert groups_of(student) == {"G31": Group.Kind.TD, "G31A": Group.Kind.TP, "TP9": Group.Kind.TP}
    assert email_of({"mail": "a@example.org"}, {}) == "a@example.org"
    assert email_of({}, {"adresses": ["bruit", {"email_univ": "b@example.org"}]}) == "b@example.org"
    assert email_of({}, {"adresses": []}) == ""
    assert email_of({}, {"adresses": [{"typeadresse": "domicile"}, {"email": "c@example.org"}]}) == "c@example.org"


# --- Synchronisation ----------------------------------------------------------------------------


def test_premiere_synchronisation(scodoc, connector):
    run = sync_connector(connector)
    assert run.status == SyncRun.Status.SUCCESS, run.report
    report = run.report
    assert report["students_created"] == 5
    assert report["enrollments_created"] == 5
    assert report["semesters_created"] == 2  # deux formsemestres de S3 → un seul semestre
    assert [f["semester"] for f in report["formsemestres"]] == [1, 3, 3]
    assert report["skipped"] == [{"student": "Sansnip Camille", "reasons": ["NIP invalide (4 à 20 chiffres)"]}]
    assert "99200" not in json.dumps(report)  # aucun NIP dans le rapport

    alice = User.objects.get(student_number="99200001")
    assert (alice.username, alice.last_name, alice.email) == ("p99200001", "Martin", "alice.martin@example.org")
    assert not alice.has_usable_password()
    assert User.objects.get(student_number="99200004").email == "chloe.petit@example.org"
    e = enrollment("99200001")
    assert e.source == Enrollment.Origin.SCODOC and e.track is None
    assert sorted(e.groups.values_list("name", "kind")) == [("TD1", "td"), ("TP1A", "tp")]
    assert list(enrollment("99200004").groups.values_list("name", flat=True)) == ["TD1"]  # DEM ignoré
    assert [enrollment(nip, 3).track for nip in ("99200005", "99200006")] == list(
        Track.objects.filter(code__in=["ESE", "ARI"]).order_by("-code")
    )  # ESE ; AII → ARI par la correspondance
    assert Group.objects.get(name="Robot").kind == Group.Kind.OTHER
    assert Semester.objects.get(number=3).academic_year.label == "2026-2027"
    assert scodoc.tokens == 1


def test_idempotente(scodoc, connector):
    sync_connector(connector)
    report = sync_connector(connector).report
    assert report["enrollments_unchanged"] == 5
    assert report["students_created"] == report["students_updated"] == report["enrollments_created"] == 0
    assert report["enrollments_archived"] == 0


def test_changements_et_archivage(scodoc, connector):
    sync_connector(connector)
    scodoc.students[101][0]["groups"][1]["group_name"] = "TD2"  # Alice change de TD
    scodoc.students[101][0]["nom"] = "Martin-Leroy"
    del scodoc.students[101][1]  # Bruno n'est plus inscrit
    report = sync_connector(connector).report
    assert report["students_updated"] == 1
    assert report["enrollments_updated"] == 1
    assert report["enrollments_archived"] == 1
    assert enrollment("99200002").status == Enrollment.Status.ARCHIVED
    assert "TD2" in enrollment("99200001").groups.values_list("name", flat=True)

    scodoc.students[101].append({"id": 2, "code_nip": "99200002", "nom": "Durand", "prenom": "Bruno", "groups": []})
    sync_connector(connector)
    assert enrollment("99200002").status == Enrollment.Status.ACTIVE  # réinscrit : réactivé


def test_semestre_vide_non_archive(scodoc, connector):
    sync_connector(connector)
    scodoc.students[101] = []
    run = sync_connector(connector)
    assert run.report["enrollments_archived"] == 0
    assert any("aucun inscrit" in w for w in run.report["warnings"])
    assert enrollment("99200001").status == Enrollment.Status.ACTIVE


def test_etudiant_ecarte_non_archive(scodoc, connector):
    sync_connector(connector)
    scodoc.students[101][0]["prenom"] = ""  # fiche abîmée : Alice est écartée…
    report = sync_connector(connector).report
    assert report["skipped"][0] == {"student": "Martin", "reasons": ["prénom manquant"]}
    assert enrollment("99200001").status == Enrollment.Status.ACTIVE  # … mais pas archivée


def test_identifiant_pris_ecarte(scodoc, connector):
    StudentFactory(username="p99200002", student_number="99999999")
    report = sync_connector(connector).report
    assert {"student": "Durand Bruno", "reasons": ["identifiant p99200002 déjà utilisé par un autre compte"]} in report[
        "skipped"
    ]
    assert not User.objects.filter(student_number="99200002").exists()
    assert report["enrollments_created"] == 4


def test_inscription_csv_reprise_par_scodoc(scodoc, connector):
    semester = SemesterFactory(department=connector.department, number=1)
    student = StudentFactory(student_number="99200001", username="p99200001")
    archived_csv = EnrollmentFactory.create(semester=semester, source=Enrollment.Origin.CSV)
    EnrollmentFactory(student=student, semester=semester, source=Enrollment.Origin.CSV)
    report = sync_connector(connector).report
    assert enrollment("99200001").source == Enrollment.Origin.SCODOC
    assert report["enrollments_updated"] == 1
    archived_csv.refresh_from_db()
    assert archived_csv.status == Enrollment.Status.ACTIVE  # une inscription CSV n'est pas archivée par ScoDoc


def test_double_inscription_meme_semestre(scodoc, connector):
    hugo = dict(scodoc.students[103][0])
    hugo["groups"] = [{"partition_name": "Projets", "group_name": "Drone"}]
    scodoc.students[104].append(hugo)
    report = sync_connector(connector).report
    assert report["enrollments_created"] == 5
    assert sorted(enrollment("99200005", 3).groups.values_list("name", flat=True)) == ["Drone", "TD31"]


def test_parcours_et_semestres_hors_norme(scodoc, connector):
    connector.track_map = {}
    connector.save()
    scodoc.formsemestres.append({"id": 900, "semestre_id": 0, "titre": "Passerelle"})
    report = sync_connector(connector).report
    assert enrollment("99200006", 3).track is None
    assert any("parcours AII sans correspondance" in w for w in report["warnings"])
    assert any("Passerelle" in w for w in report["warnings"])


def test_simulation(scodoc, connector):
    run = sync_connector(connector, dry_run=True)
    assert run.status == SyncRun.Status.SUCCESS
    assert run.report["students_created"] == 5 and run.report["applied"] is False
    assert not Enrollment.objects.exists()


def test_identifiants_absents(scodoc, connector, monkeypatch):
    monkeypatch.delenv("SCODOC_TEST_PASSWORD")
    run = sync_connector(connector)
    assert run.status == SyncRun.Status.FAILED
    assert run.report["error"] == "Identifiants absents : définir SCODOC_TEST_USERNAME et SCODOC_TEST_PASSWORD."
    assert scodoc.tokens == 0


def test_erreur_scodoc_rien_n_est_ecrit(scodoc, connector):
    scodoc.failing.add(104)
    run = sync_connector(connector)
    assert run.status == SyncRun.Status.FAILED
    assert "HTTP 503" in run.report["error"]
    assert not Enrollment.objects.exists()
    assert run.ended_at is not None


def test_erreur_inattendue(scodoc, connector, monkeypatch):
    monkeypatch.setattr("apps.integrations.scodoc.sync.write_rows", lambda *a, **k: 1 / 0)
    run = sync_connector(connector)
    assert run.status == SyncRun.Status.FAILED
    assert run.report["error"] == "Erreur inattendue (voir les journaux)."


def test_referentiel_ambigu(scodoc, connector):
    from tests.factories import ProgrammeFactory

    ProgrammeFactory(version="PN 2022")
    run = sync_connector(connector)
    assert run.status == SyncRun.Status.FAILED
    assert "Plusieurs référentiels" in run.report["error"]


def test_une_seule_synchronisation_a_la_fois(connector):
    run = start_run(connector)
    with pytest.raises(SyncAlreadyRunning):
        start_run(connector)
    SyncRun.objects.filter(pk=run.pk).update(started_at=timezone.now() - datetime.timedelta(hours=2))
    start_run(connector)  # une synchronisation bloquée depuis plus d'une heure est déclarée interrompue
    run.refresh_from_db()
    assert run.status == SyncRun.Status.FAILED
    assert run.report["error"] == "Synchronisation interrompue."


def test_reponse_sans_jeton_valide(scodoc, connector):
    scodoc.router.post("/api/tokens").mock(return_value=httpx.Response(401))
    run = sync_connector(connector)
    assert run.report["error"] == "ScoDoc refuse les identifiants du connecteur."


def test_semestre_dont_tous_les_inscrits_sont_ecartes(scodoc, connector):
    scodoc.students[101] = [s for s in scodoc.students[101] if not s["code_nip"]]
    run = sync_connector(connector)
    assert run.status == SyncRun.Status.SUCCESS
    assert not Semester.objects.filter(number=1).exists()
    assert len(run.report["skipped"]) == 1
