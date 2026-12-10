"""Fabriques de données de test. Valeurs factices uniquement (aucun identifiant ni NIP réel)."""

from __future__ import annotations

import datetime

import factory

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import Department, User
from apps.organization.models import AcademicYear, Enrollment, Group, Semester
from apps.referentials.models import Competence, LearningOutcome, Level, Programme, Track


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


class ProgrammeFactory(factory.django.DjangoModelFactory[Programme]):
    class Meta:
        model = Programme
        django_get_or_create = ("code", "version")

    code = "GEII"
    version = "PN 2027"
    name = "Génie électrique et informatique industrielle"


class TrackFactory(factory.django.DjangoModelFactory[Track]):
    class Meta:
        model = Track
        django_get_or_create = ("programme", "code")

    programme = factory.SubFactory(ProgrammeFactory)
    code = "ESE"
    name = "Électronique et systèmes embarqués"


class CompetenceFactory(factory.django.DjangoModelFactory[Competence]):
    class Meta:
        model = Competence

    programme = factory.SubFactory(ProgrammeFactory)
    number = factory.Sequence(lambda n: n + 1)
    short_name = factory.Sequence(lambda n: f"Compétence {n + 1}")
    name = factory.LazyAttribute(lambda c: f"{c.short_name} (intitulé)")


class LevelFactory(factory.django.DjangoModelFactory[Level]):
    class Meta:
        model = Level

    competence = factory.SubFactory(CompetenceFactory)
    number = 1


class LearningOutcomeFactory(factory.django.DjangoModelFactory[LearningOutcome]):
    class Meta:
        model = LearningOutcome

    level = factory.SubFactory(LevelFactory)
    code = factory.Sequence(lambda n: f"AC{n:04d}")
    text = factory.LazyAttribute(lambda o: f"Apprentissage {o.code}")


class AcademicYearFactory(factory.django.DjangoModelFactory[AcademicYear]):
    class Meta:
        model = AcademicYear
        django_get_or_create = ("label",)

    label = "2026-2027"
    start = datetime.date(2026, 9, 1)
    end = datetime.date(2027, 8, 31)


class SemesterFactory(factory.django.DjangoModelFactory[Semester]):
    class Meta:
        model = Semester

    department = factory.SubFactory(DepartmentFactory)
    academic_year = factory.SubFactory(AcademicYearFactory)
    number = 1
    programme = factory.SubFactory(ProgrammeFactory)


class GroupFactory(factory.django.DjangoModelFactory[Group]):
    class Meta:
        model = Group

    semester = factory.SubFactory(SemesterFactory)
    name = factory.Sequence(lambda n: f"TD{n}")
    kind = Group.Kind.TD


class EnrollmentFactory(factory.django.DjangoModelFactory[Enrollment]):
    class Meta:
        model = Enrollment
        skip_postgeneration_save = True

    student = factory.SubFactory(StudentFactory)
    semester = factory.SubFactory(SemesterFactory)
    source = Enrollment.Origin.CSV

    @factory.post_generation
    def groups(self, create: bool, extracted: list[Group] | None, **kwargs: object) -> None:
        if create and extracted:
            self.groups.set(extracted)
