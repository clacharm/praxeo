"""Une promotion factice : GEII (S1 avec deux groupes, S3) et un autre département."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from apps.authz.roles import ScopeType
from apps.core.models import Department, User
from apps.organization.models import Enrollment, Group, Semester
from tests.factories import (
    DepartmentFactory,
    EnrollmentFactory,
    GroupFactory,
    RoleAssignmentFactory,
    SemesterFactory,
)


@dataclass
class Promo:
    geii: Department
    other: Department
    s1: Semester
    s3: Semester
    td1: Group
    td2: Group
    alice: Enrollment  # S1, TD1
    bruno: Enrollment  # S1, TD2
    chloe: Enrollment  # S3
    foreign: Enrollment  # autre département

    def staff(self, role: str, scope_type: str = ScopeType.DEPARTMENT, scope_id=None, department=None) -> User:
        return RoleAssignmentFactory.create(
            role=role, department=department or self.geii, scope_type=scope_type, scope_id=scope_id
        ).user


@pytest.fixture
def promo(db) -> Promo:
    geii = DepartmentFactory.create(code="GEII")
    other = DepartmentFactory.create(code="MMI")
    s1 = SemesterFactory.create(department=geii, number=1)
    s3 = SemesterFactory.create(department=geii, number=3)
    td1 = GroupFactory.create(semester=s1, name="TD1")
    td2 = GroupFactory.create(semester=s1, name="TD2")
    return Promo(
        geii=geii,
        other=other,
        s1=s1,
        s3=s3,
        td1=td1,
        td2=td2,
        alice=EnrollmentFactory.create(semester=s1, groups=[td1]),
        bruno=EnrollmentFactory.create(semester=s1, groups=[td2]),
        chloe=EnrollmentFactory.create(semester=s3),
        foreign=EnrollmentFactory.create(semester=SemesterFactory.create(department=other)),
    )
