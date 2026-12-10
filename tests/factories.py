"""Fabriques de données de test. Valeurs factices uniquement (aucun identifiant ni NIP réel)."""

from __future__ import annotations

import factory

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import Department, User


class UserFactory(factory.django.DjangoModelFactory[User]):
    class Meta:
        model = User
        django_get_or_create = ("username",)

    username = factory.Sequence(lambda n: f"agent{n:04d}")
    first_name = factory.Faker("first_name", locale="fr_FR")
    last_name = factory.Faker("last_name", locale="fr_FR")
    email = factory.LazyAttribute(lambda u: f"{u.username}@example.org")
    is_active = True


class StudentFactory(UserFactory):
    # NIP factice sur 8 chiffres, préfixe 99 réservé aux tests.
    student_number = factory.Sequence(lambda n: f"99{n:06d}")
    username = factory.LazyAttribute(lambda u: f"p{u.student_number}")  # type: ignore[assignment]
    email = factory.Sequence(lambda n: f"etudiant{n:04d}@example.org")  # type: ignore[assignment]


class DepartmentFactory(factory.django.DjangoModelFactory[Department]):
    class Meta:
        model = Department
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"DEP{n}")
    name = factory.LazyAttribute(lambda d: f"Département {d.code}")


class RoleAssignmentFactory(factory.django.DjangoModelFactory[RoleAssignment]):
    class Meta:
        model = RoleAssignment

    user = factory.SubFactory(UserFactory)
    role = Role.DIRECTOR
    department = factory.SubFactory(DepartmentFactory)
