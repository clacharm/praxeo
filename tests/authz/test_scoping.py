"""Filtre de périmètre, vues de base et matrice des droits sur un modèle factice."""

from __future__ import annotations

import uuid

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.authz.api import ScopedViewSet
from apps.authz.roles import Role, ScopeType
from apps.authz.scoping import ScopeNotRegistered, scope_queryset
from tests.authz.testapp.models import ScopedThing, UnscopedThing
from tests.factories import DepartmentFactory, RoleAssignmentFactory, StudentFactory, UserFactory

pytestmark = [pytest.mark.django_db]


@pytest.mark.unit
def test_scope_non_enregistre_refuse():
    with pytest.raises(ScopeNotRegistered):
        scope_queryset(UserFactory.create(), UnscopedThing.objects.all())


@pytest.mark.unit
@pytest.mark.security
def test_anonyme_et_inactif_ne_voient_rien():
    ScopedThing.objects.create(department=DepartmentFactory.create(), title="x")
    assert not scope_queryset(AnonymousUser(), ScopedThing.objects.all()).exists()
    inactive = RoleAssignmentFactory.create().user
    inactive.is_active = False
    assert not scope_queryset(inactive, ScopedThing.objects.all()).exists()


@pytest.mark.unit
def test_get_queryset_non_redefinissable():
    with pytest.raises(TypeError, match="base_queryset"):

        class Bad(ScopedViewSet):
            def get_queryset(self):  # type: ignore[misc]
                return UnscopedThing.objects.all()


@pytest.mark.unit
@pytest.mark.security
def test_controle_de_creation_non_masquable():
    from rest_framework import mixins

    with pytest.raises(TypeError, match="contrôle de création"):

        class Bad(mixins.CreateModelMixin, ScopedViewSet):
            pass


@pytest.mark.unit
@pytest.mark.security
def test_controle_de_modification_non_masquable():
    from rest_framework import mixins

    with pytest.raises(TypeError, match="contrôle de modification"):

        class Bad(mixins.UpdateModelMixin, ScopedViewSet):
            pass


@pytest.mark.unit
def test_base_queryset_obligatoire():
    with pytest.raises(NotImplementedError):
        ScopedViewSet().base_queryset()


# --- Matrice rôle × action sur le modèle factice (département A) -----------------------

ACTIONS = ["list", "retrieve", "create", "update", "delete"]
# Résultat attendu : nombre d'objets listés, ou code HTTP.
MATRIX = {
    "directeur_A": {"list": 1, "retrieve": 200, "create": 201, "update": 200, "delete": 204},
    "responsable_situation_A": {"list": 1, "retrieve": 200, "create": 403, "update": 403, "delete": 403},
    "directeur_B": {"list": 0, "retrieve": 404, "create": 403, "update": 404, "delete": 404},
    "etudiant_proprietaire": {"list": 1, "retrieve": 200, "create": 403, "update": 200, "delete": 403},
    "inconnu": {"list": 0, "retrieve": 404, "create": 403, "update": 404, "delete": 404},
}


@pytest.fixture
def world():
    dep_a, dep_b = DepartmentFactory.create(code="A"), DepartmentFactory.create(code="B")
    owner = StudentFactory.create()
    thing = ScopedThing.objects.create(department=dep_a, owner=owner, title="trace factice")
    users = {
        "directeur_A": RoleAssignmentFactory.create(department=dep_a).user,
        "responsable_situation_A": RoleAssignmentFactory.create(
            department=dep_a, role=Role.SITUATION_LEAD, scope_type=ScopeType.SITUATION, scope_id=uuid.uuid4()
        ).user,
        "directeur_B": RoleAssignmentFactory.create(department=dep_b).user,
        "etudiant_proprietaire": owner,
        "inconnu": UserFactory.create(),
    }
    return dep_a, thing, users


@pytest.mark.security
@pytest.mark.urls("tests.authz.urls_testapp")
@pytest.mark.parametrize("who", list(MATRIX))
@pytest.mark.parametrize("action", ACTIONS)
def test_matrice_roles_modele_factice(client, world, who, action):
    dep_a, thing, users = world
    client.force_login(users[who])
    url, detail = "/api/v1/things/", f"/api/v1/things/{thing.pk}/"
    expected = MATRIX[who][action]
    before = ScopedThing.objects.count()
    if action == "list":
        response = client.get(url)
        assert response.status_code == 200
        assert response.json()["count"] == expected
        return
    if action == "retrieve":
        response = client.get(detail)
    elif action == "create":
        response = client.post(url, {"department": dep_a.pk, "title": "nouvelle"}, content_type="application/json")
    elif action == "update":
        response = client.patch(detail, {"title": "modifiée"}, content_type="application/json")
    else:
        response = client.delete(detail)
    assert response.status_code == expected
    if action == "create" and expected == 403:
        assert ScopedThing.objects.count() == before  # création annulée
    if action == "delete" and expected != 204:
        assert ScopedThing.objects.filter(pk=thing.pk).exists()


@pytest.mark.security
@pytest.mark.urls("tests.authz.urls_testapp")
def test_modification_hors_perimetre_annulee(client, world):
    dep_a, thing, users = world
    dep_b = DepartmentFactory.create(code="B")
    client.force_login(users["directeur_A"])
    response = client.patch(
        f"/api/v1/things/{thing.pk}/",
        {"department": str(dep_b.pk), "title": "déplacée"},
        content_type="application/json",
    )
    assert response.status_code == 403
    thing.refresh_from_db()
    assert (thing.department_id, thing.title) == (dep_a.pk, "trace factice")


@pytest.mark.security
@pytest.mark.urls("tests.authz.urls_testapp")
def test_objet_hors_perimetre_renvoie_404(client, world):
    _, thing, users = world
    client.force_login(users["directeur_B"])
    response = client.get(f"/api/v1/things/{thing.pk}/")
    assert response.status_code == 404
    missing = client.get("/api/v1/things/999999/")
    assert response.json() == missing.json()  # rien ne distingue « hors périmètre » de « inexistant »
