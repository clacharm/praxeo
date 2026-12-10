"""Qui voit quels semestres, groupes et inscriptions."""

from __future__ import annotations

import datetime

import pytest

from apps.authz.roles import Role, ScopeType
from apps.authz.scoping import scope_queryset
from apps.organization.models import Enrollment, Group, Semester
from tests.factories import RoleAssignmentFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.security]


def visible(user, model):
    return set(scope_queryset(user, model.objects.all()))


def test_directeur_voit_son_departement(promo):
    director = promo.staff(Role.DIRECTOR)
    assert visible(director, Enrollment) == {promo.alice, promo.bruno, promo.chloe}
    assert visible(director, Semester) == {promo.s1, promo.s3}
    assert visible(director, Group) == {promo.td1, promo.td2}


@pytest.mark.parametrize("role", [Role.PAE_REFERENT, Role.PPP_TEACHER])
def test_referent_selon_son_perimetre(promo, role):
    assert visible(promo.staff(role), Enrollment) == {promo.alice, promo.bruno, promo.chloe}
    assert visible(promo.staff(role, ScopeType.SEMESTER, promo.s3.pk), Enrollment) == {promo.chloe}
    assert visible(promo.staff(role, ScopeType.GROUP, promo.td1.pk), Enrollment) == {promo.alice}


def test_perimetre_d_un_autre_departement_ignore(promo):
    # Affectation dans MMI qui pointe un groupe de GEII : sans effet.
    user = promo.staff(Role.PAE_REFERENT, ScopeType.GROUP, promo.td1.pk, department=promo.other)
    assert visible(user, Enrollment) == set()
    user = promo.staff(Role.PAE_REFERENT, ScopeType.SEMESTER, promo.s1.pk, department=promo.other)
    assert visible(user, Enrollment) == set()


@pytest.mark.parametrize("role", [Role.ADMIN, Role.SITUATION_LEAD])
def test_autres_roles_voient_semestres_mais_pas_les_etudiants(promo, role):
    scope = ScopeType.SITUATION if role == Role.SITUATION_LEAD else ScopeType.DEPARTMENT
    user = promo.staff(role, scope, None if scope == ScopeType.DEPARTMENT else promo.s1.pk)
    assert visible(user, Enrollment) == set()
    assert visible(user, Semester) == {promo.s1, promo.s3}


def test_etudiant_voit_ses_inscriptions_semestres_et_groupes(promo):
    alice = promo.alice.student
    assert visible(alice, Enrollment) == {promo.alice}
    assert visible(alice, Semester) == {promo.s1}
    assert visible(alice, Group) == {promo.td1}


def test_autre_departement_et_inconnu(promo):
    assert visible(promo.staff(Role.DIRECTOR, department=promo.other), Enrollment) == {promo.foreign}
    assert visible(UserFactory.create(), Enrollment) == set()
    assert visible(UserFactory.create(), Semester) == set()


def test_role_expire_sans_effet(promo):
    user = RoleAssignmentFactory.create(
        role=Role.DIRECTOR, department=promo.geii, valid_to=datetime.date(2020, 1, 1)
    ).user
    assert visible(user, Enrollment) == set()
