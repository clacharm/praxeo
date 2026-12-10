"""Affectations de rôles : périmètres permis, période de validité, prédicats."""

from __future__ import annotations

import datetime
import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.authz.rules import has_role_in_department, is_director_of, is_owner
from tests.factories import DepartmentFactory, RoleAssignmentFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.unit]

TODAY = timezone.localdate()


def test_role_perimetre_valide():
    dep = DepartmentFactory.create()
    bad = RoleAssignment(user=UserFactory.create(), role=Role.SITUATION_LEAD, department=dep)
    with pytest.raises(ValidationError, match="Situation"):
        bad.full_clean()
    ok = RoleAssignment(
        user=bad.user, role=Role.SITUATION_LEAD, department=dep, scope_type=ScopeType.SITUATION, scope_id=uuid.uuid4()
    )
    ok.full_clean()


def test_role_perimetre_sans_identifiant_refuse():
    dep = DepartmentFactory.create()
    user = UserFactory.create()
    with pytest.raises(ValidationError, match="identifiant du périmètre"):
        RoleAssignment(user=user, role=Role.SITUATION_LEAD, department=dep, scope_type=ScopeType.SITUATION).clean()
    with pytest.raises(ValidationError, match="pas d'identifiant"):
        RoleAssignment(user=user, role=Role.DIRECTOR, department=dep, scope_id=uuid.uuid4()).clean()


@pytest.mark.security
def test_contrainte_base_perimetre_incoherent():
    with pytest.raises(IntegrityError):
        RoleAssignmentFactory.create(role=Role.SITUATION_LEAD, scope_type=ScopeType.SITUATION, scope_id=None)


def test_contrainte_base_periode_inversee():
    with pytest.raises(IntegrityError):
        RoleAssignmentFactory.create(valid_from=TODAY, valid_to=TODAY - datetime.timedelta(days=1))


@pytest.mark.security
def test_role_hors_periode_ignore():
    dep = DepartmentFactory.create()
    expired = RoleAssignmentFactory.create(department=dep, valid_to=TODAY - datetime.timedelta(days=1))
    future = RoleAssignmentFactory.create(department=dep, valid_from=TODAY + datetime.timedelta(days=1))
    current = RoleAssignmentFactory.create(department=dep, valid_from=TODAY, valid_to=TODAY)
    assert set(RoleAssignment.objects.active()) == {current}
    assert not is_director_of(expired.user, dep)
    assert not is_director_of(future.user, dep)
    assert is_director_of(current.user, dep)


@pytest.mark.security
def test_compte_desactive_sans_droit():
    role = RoleAssignmentFactory.create(user=UserFactory.create(is_active=False))
    assert not RoleAssignment.objects.active().exists()
    assert not is_director_of(role.user, role.department)


def test_directeur_voit_son_departement_seulement():
    geii, gmp = DepartmentFactory.create(code="GEII"), DepartmentFactory.create(code="GMP")
    director = RoleAssignmentFactory.create(department=geii).user
    assert is_director_of(director, geii)
    assert not is_director_of(director, gmp)
    assert not is_director_of(director, object())  # objet sans département


def test_role_quelconque_dans_le_departement():
    geii = DepartmentFactory.create()
    lead = RoleAssignmentFactory.create(
        department=geii, role=Role.SITUATION_LEAD, scope_type=ScopeType.SITUATION, scope_id=uuid.uuid4()
    ).user
    assert has_role_in_department(lead, geii)
    assert not is_director_of(lead, geii)
    assert not has_role_in_department(lead, None)


def test_proprietaire():
    user = UserFactory.create()

    class Obj:
        owner_id = user.pk

    assert is_owner(user, Obj())
    assert not is_owner(UserFactory.create(), Obj())
    assert not is_owner(user, None)


def test_libelle_affectation():
    dep = DepartmentFactory.create(code="GEII")
    assert str(RoleAssignmentFactory.create(department=dep)) == "Directeur des études · GEII"
    lead = RoleAssignmentFactory.create(
        department=dep, role=Role.JURY_MEMBER, scope_type=ScopeType.JURY, scope_id=uuid.uuid4()
    )
    assert str(lead) == "Membre de jury · GEII [jury]"
