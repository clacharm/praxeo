"""Traces : dépôt, idempotence, lecture par périmètre, contextualisation, suppression douce."""

from __future__ import annotations

import io
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from PIL import ExifTags, Image

from apps.authz.roles import Role, ScopeType
from apps.organization.models import Enrollment
from apps.situations.models import Situation
from apps.traces.models import StoredFile, Trace, TraceFile
from apps.traces.services.storage import protected_storage
from tests.factories import RoleAssignmentFactory, UserFactory
from tests.fixtures import make_images as img

pytestmark = [pytest.mark.django_db]

URL = "/api/v1/traces/"
PDF = b"%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"


@pytest.fixture
def world(promo):
    """Une SAÉ en S1 (Alice, Bruno), une SAÉ en S3 (Chloé), la situation personnelle d'Alice."""
    s1_sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s1, title="SAÉ 1.01"
    )
    s3_sae = Situation.objects.create(
        department=promo.geii, kind="sae", origin="institutional", semester=promo.s3, title="SAÉ 3.01"
    )
    alice_own = Situation.objects.create(
        department=promo.geii, kind="personal", origin="personal", owner=promo.alice.student, title="Club robotique"
    )
    return promo, s1_sae, s3_sae, alice_own


def make_trace(owner, situation, **kwargs) -> Trace:
    return Trace.objects.create(owner=owner, situation=situation, title=kwargs.pop("title", "Trace"), **kwargs)


def deposit(client, situation, **data):
    payload = {"situation": str(situation.pk), "title": "Montage du hacheur", **data}
    return client.post(URL, payload)  # multipart par défaut


def detail(trace) -> str:
    return f"{URL}{trace.pk}/"


# --- Modèle ---------------------------------------------------------------------------


@pytest.mark.unit
def test_type_et_statut_deduits(world):
    promo, s1_sae, *_ = world
    trace = make_trace(promo.alice.student, s1_sae, body="x")
    trace.refresh_derived()
    assert (trace.kind, trace.context_status) == ("text", "to_contextualize")
    trace.url = "https://example.org/doc"
    trace.context = {"who": "seule", "when": "octobre", "what": "câblage", "where": "salle B12"}
    trace.refresh_derived()
    assert (trace.kind, trace.context_status) == ("link", "done")
    image = StoredFile.objects.create(sha256="a" * 64, size=1, mime="image/jpeg", storage_key="a.jpg")
    TraceFile.objects.create(trace=trace, stored_file=image)
    trace.refresh_derived()
    assert trace.kind == "photo"
    pdf = StoredFile.objects.create(sha256="b" * 64, size=1, mime="application/pdf", storage_key="b.pdf")
    TraceFile.objects.create(trace=trace, stored_file=pdf, order=1)
    trace.refresh_derived()
    assert trace.kind == "document"
    assert str(trace) == "Trace" and str(TraceFile.objects.first()) == "a" * 64


@pytest.mark.unit
def test_client_uuid_unique_par_etudiant(world):
    promo, s1_sae, *_ = world
    key = uuid.uuid4()
    make_trace(promo.alice.student, s1_sae, client_uuid=key)
    make_trace(promo.bruno.student, s1_sae, client_uuid=key)  # autre étudiant : permis
    with pytest.raises(IntegrityError), transaction.atomic():
        make_trace(promo.alice.student, s1_sae, client_uuid=key)


# --- Dépôt ----------------------------------------------------------------------------


@pytest.mark.api
def test_depot_texte(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    response = deposit(client, s1_sae, body="J'ai câblé la carte.")
    assert response.status_code == 201, response.json()
    data = response.json()
    assert (data["kind"], data["context_status"], data["can_edit"]) == ("text", "to_contextualize", True)
    assert data["situation"] == {"uuid": str(s1_sae.pk), "title": "SAÉ 1.01", "kind": "sae"}
    assert data["owner"]["uuid"] == str(promo.alice.student.uuid)
    assert data["contextualization"] == {"who": "", "when": "", "what": "", "where": ""}


@pytest.mark.api
def test_depot_lien_dans_sa_situation_personnelle(client, world):
    promo, _, _, alice_own = world
    client.force_login(promo.alice.student)
    response = deposit(client, alice_own, url="https://example.org/robot")
    assert response.status_code == 201
    assert response.json()["kind"] == "link"


@pytest.mark.api
def test_depot_photo_et_pdf(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    photo = SimpleUploadedFile("IMG_0042.jpg", img.jpeg_with_gps())
    pdf = SimpleUploadedFile("compte-rendu.pdf", PDF)
    response = deposit(client, s1_sae, files=[photo, pdf])
    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["kind"] == "document"
    assert [(f["caption"], f["mime"]) for f in data["files"]] == [
        ("IMG_0042.jpg", "image/jpeg"),
        ("compte-rendu.pdf", "application/pdf"),
    ]
    stored = StoredFile.objects.get(pk=data["files"][0]["sha256"])
    with protected_storage().open(stored.storage_key, "rb") as fh:
        exif = Image.open(io.BytesIO(fh.read())).getexif()
    assert ExifTags.IFD.GPSInfo not in exif  # position GPS retirée


@pytest.mark.api
def test_photos_seules(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    response = deposit(client, s1_sae, files=[SimpleUploadedFile("a.png", img.png_rgba())])
    assert response.json()["kind"] == "photo"


@pytest.mark.api
def test_fichier_refuse_rien_n_est_ecrit(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    good = SimpleUploadedFile("ok.pdf", PDF)
    bad = SimpleUploadedFile("virus.exe", b"MZ\x90\x00\x03\x00\x00\x00")
    response = deposit(client, s1_sae, files=[good, bad])
    assert response.status_code == 400
    assert "virus.exe : Type de fichier non accepté" in response.json()["files"][0]
    assert not Trace.objects.exists()
    assert not TraceFile.objects.exists()


@pytest.mark.api
def test_trop_de_fichiers(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    files = [SimpleUploadedFile(f"{i}.pdf", PDF) for i in range(11)]
    assert deposit(client, s1_sae, files=files).status_code == 400


@pytest.mark.api
def test_trace_vide_refusee(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    response = deposit(client, s1_sae, body="   ")
    assert response.status_code == 400
    assert "Ajoutez un texte" in str(response.json())


@pytest.mark.api
@pytest.mark.security
def test_depot_reserve_au_public_de_la_sae(client, world):
    promo, s1_sae, *_ = world
    s1_sae.audience_groups.add(promo.td1)  # Alice (TD1) ; pas Bruno (TD2)
    client.force_login(promo.alice.student)
    assert deposit(client, s1_sae, body="x").status_code == 201
    client.force_login(promo.bruno.student)
    assert deposit(client, s1_sae, body="x").status_code == 400  # invisible
    # Bruno voit la SAÉ par un rôle d'animateur, mais n'est pas de son public : dépôt refusé.
    RoleAssignmentFactory.create(
        user=promo.bruno.student,
        role=Role.ANIMATOR,
        department=promo.geii,
        scope_type=ScopeType.SITUATION,
        scope_id=s1_sae.pk,
    )
    assert deposit(client, s1_sae, body="x").status_code == 403
    assert Trace.objects.count() == 1


@pytest.mark.api
@pytest.mark.security
def test_ou_deposer(client, world):
    promo, s1_sae, s3_sae, alice_own = world
    client.force_login(promo.bruno.student)
    assert deposit(client, alice_own, body="x").status_code == 400  # situation invisible
    assert deposit(client, s3_sae, body="x").status_code == 400  # SAÉ d'un autre semestre : invisible
    client.force_login(promo.staff(Role.DIRECTOR))
    assert deposit(client, s1_sae, body="x").status_code == 403  # personnel : pas de dépôt
    # Inscription archivée, mais la SAÉ reste visible par un rôle d'animateur : dépôt refusé.
    promo.bruno.status = Enrollment.Status.ARCHIVED
    promo.bruno.save()
    RoleAssignmentFactory.create(
        user=promo.bruno.student,
        role=Role.ANIMATOR,
        department=promo.geii,
        scope_type=ScopeType.SITUATION,
        scope_id=s1_sae.pk,
    )
    client.force_login(promo.bruno.student)
    assert deposit(client, s1_sae, body="x").status_code == 403
    assert not Trace.objects.exists()


@pytest.mark.api
def test_depot_idempotent(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    key = str(uuid.uuid4())
    first = deposit(client, s1_sae, body="x", client_uuid=key)
    again = deposit(client, s1_sae, body="x", client_uuid=key)
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["uuid"] == again.json()["uuid"]
    assert Trace.objects.count() == 1
    client.delete(detail(Trace.objects.get()))
    after_delete = deposit(client, s1_sae, body="x", client_uuid=key)
    assert after_delete.status_code == 400
    assert "supprimée" in str(after_delete.json())
    assert deposit(client, s1_sae, body="x", client_uuid="pas-un-uuid").status_code == 400


# --- Lecture --------------------------------------------------------------------------


@pytest.mark.security
def test_qui_voit_quelle_trace(client, world):
    promo, s1_sae, s3_sae, alice_own = world
    alice_sae = make_trace(promo.alice.student, s1_sae, body="a")
    alice_perso = make_trace(promo.alice.student, alice_own, body="b")
    bruno_sae = make_trace(promo.bruno.student, s1_sae, body="c")
    chloe_sae = make_trace(promo.chloe.student, s3_sae, body="d")
    every = {alice_sae, alice_perso, bruno_sae, chloe_sae}

    def visible(user):
        client.force_login(user)
        return {Trace.objects.get(pk=t["uuid"]) for t in client.get(URL).json()["results"]}

    assert visible(promo.alice.student) == {alice_sae, alice_perso}
    assert visible(promo.bruno.student) == {bruno_sae}
    assert visible(promo.staff(Role.DIRECTOR)) == every
    assert visible(promo.staff(Role.DIRECTOR, department=promo.other)) == set()
    assert visible(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s1_sae.pk)) == {alice_sae, bruno_sae}
    assert visible(promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk)) == {alice_sae, alice_perso}
    assert visible(promo.staff(Role.PPP_TEACHER)) == set()
    assert visible(UserFactory.create()) == set()


@pytest.mark.security
def test_fichiers_lisibles_selon_la_trace(client, world, upload):
    from apps.traces.services.storage import store_upload

    promo, s1_sae, *_ = world
    stored = store_upload(upload(img.png_rgba(), "schema.png"), user=promo.alice.student)
    trace = make_trace(promo.alice.student, s1_sae)
    TraceFile.objects.create(trace=trace, stored_file=stored)
    file_url = f"/api/v1/files/{stored.pk}"
    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s1_sae.pk))
    assert client.get(file_url).status_code == 200
    client.force_login(promo.bruno.student)
    assert client.get(file_url).status_code == 404
    trace.deleted_at = trace.captured_at
    trace.save()
    client.force_login(promo.staff(Role.SITUATION_LEAD, ScopeType.SITUATION, s1_sae.pk))
    assert client.get(file_url).status_code == 404  # trace supprimée : plus de droit


@pytest.mark.api
def test_filtres_de_la_bibliotheque(client, world):
    promo, s1_sae, _, alice_own = world
    make_trace(promo.alice.student, s1_sae, title="Câblage", body="hacheur")
    done = make_trace(promo.alice.student, alice_own, title="Robot", url="https://example.org", kind="link")
    done.context = {"who": "a", "when": "b", "what": "c", "where": "d"}
    done.refresh_derived()
    done.save()
    client.force_login(promo.alice.student)

    def titles(**params):
        return sorted(t["title"] for t in client.get(URL, params).json()["results"])

    assert titles() == ["Câblage", "Robot"]
    assert titles(situation=str(s1_sae.pk)) == ["Câblage"]
    assert titles(kind="link") == ["Robot"]
    assert titles(context_status="to_contextualize") == ["Câblage"]
    assert titles(q="HACHEUR") == ["Câblage"]
    assert titles(student=str(promo.alice.student.uuid)) == ["Câblage", "Robot"]
    assert titles(student="pas-un-uuid") == []


# --- Modification et suppression ------------------------------------------------------


@pytest.mark.api
def test_contextualisation_et_legendes(client, world):
    promo, s1_sae, *_ = world
    client.force_login(promo.alice.student)
    created = deposit(client, s1_sae, files=[SimpleUploadedFile("a.pdf", PDF)]).json()
    trace = Trace.objects.get(pk=created["uuid"])
    file_id = created["files"][0]["id"]
    context = {"who": "En binôme, j'ai câblé.", "when": "Octobre", "what": "Hacheur", "where": " Salle B12 "}
    response = client.patch(
        detail(trace),
        {
            "contextualization": context,
            "captions": [{"id": file_id, "caption": "Compte rendu"}],
            "title": "Hacheur série",
        },
        content_type="application/json",
    )
    assert response.status_code == 200, response.json()
    data = response.json()
    assert data["context_status"] == "done"
    assert data["contextualization"]["where"] == "Salle B12"
    assert (data["title"], data["files"][0]["caption"]) == ("Hacheur série", "Compte rendu")
    partial = client.patch(
        detail(trace), {"contextualization": {"who": "Seule"}}, content_type="application/json"
    ).json()
    assert partial["context_status"] == "to_contextualize"


@pytest.mark.api
def test_modification_sans_contenu_refusee(client, world):
    promo, s1_sae, *_ = world
    trace = make_trace(promo.alice.student, s1_sae, body="x")
    client.force_login(promo.alice.student)
    response = client.patch(detail(trace), {"body": ""}, content_type="application/json")
    assert response.status_code == 400


@pytest.mark.api
@pytest.mark.security
def test_changement_de_situation(client, world):
    promo, s1_sae, s3_sae, alice_own = world
    trace = make_trace(promo.alice.student, s1_sae, body="x")
    client.force_login(promo.alice.student)
    moved = client.patch(detail(trace), {"situation": str(alice_own.pk)}, content_type="application/json")
    assert moved.status_code == 200
    assert moved.json()["situation"]["title"] == "Club robotique"
    assert (
        client.patch(detail(trace), {"situation": str(s3_sae.pk)}, content_type="application/json").status_code == 400
    )


@pytest.mark.api
@pytest.mark.security
def test_seul_le_proprietaire_modifie(client, world):
    promo, s1_sae, *_ = world
    trace = make_trace(promo.alice.student, s1_sae, body="x")
    client.force_login(promo.staff(Role.DIRECTOR))
    assert client.get(detail(trace)).json()["can_edit"] is False
    assert client.patch(detail(trace), {"title": "y"}, content_type="application/json").status_code == 403
    assert client.delete(detail(trace)).status_code == 403
    client.force_login(promo.bruno.student)
    assert client.patch(detail(trace), {"title": "y"}, content_type="application/json").status_code == 404
    assert client.put(detail(trace), {}, content_type="application/json").status_code == 405


@pytest.mark.api
def test_suppression_douce(client, world):
    promo, s1_sae, *_ = world
    trace = make_trace(promo.alice.student, s1_sae, body="x")
    client.force_login(promo.alice.student)
    assert client.delete(detail(trace)).status_code == 204
    trace.refresh_from_db()
    assert trace.deleted_at is not None
    assert client.get(detail(trace)).status_code == 404
    assert client.get(URL).json()["count"] == 0


@pytest.mark.api
def test_situation_avec_traces_non_supprimable(client, world):
    promo, _, _, alice_own = world
    trace = make_trace(promo.alice.student, alice_own, body="x")
    client.force_login(promo.alice.student)
    url = f"/api/v1/situations/{alice_own.pk}/"
    response = client.delete(url)
    assert response.status_code == 400
    assert "contient des traces" in str(response.json())
    client.delete(detail(trace))
    assert client.delete(url).status_code == 204
    assert not Trace.objects.exists()


@pytest.mark.unit
def test_admin(admin_client, world):
    promo, s1_sae, *_ = world
    make_trace(promo.alice.student, s1_sae, body="x")
    assert admin_client.get("/admin/traces/trace/").status_code == 200
