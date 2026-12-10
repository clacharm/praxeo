"""Affectations de rôles limitées à un périmètre."""

from __future__ import annotations

import datetime
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import Department, User

from .roles import ROLE_SCOPES, Role, ScopeType


class RoleAssignmentQuerySet(models.QuerySet["RoleAssignment"]):
    def active(self, on: datetime.date | None = None) -> RoleAssignmentQuerySet:
        """Affectations en vigueur à une date (aujourd'hui par défaut), pour des comptes actifs."""
        day = on or timezone.localdate()
        return self.filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=day),
            Q(valid_to__isnull=True) | Q(valid_to__gte=day),
            user__is_active=True,
        )


class RoleAssignment(models.Model):
    """Un rôle pédagogique confié à un utilisateur, dans un département et éventuellement un périmètre plus étroit."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="roles", verbose_name="utilisateur")
    role = models.CharField("rôle", max_length=32, choices=Role.choices)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, verbose_name="département")
    # Périmètre facultatif : les clés étrangères réelles arrivent avec leurs applications (J1+).
    scope_type = models.CharField(
        "type de périmètre", max_length=32, choices=ScopeType.choices, blank=True, default=ScopeType.DEPARTMENT
    )
    scope_id = models.UUIDField("identifiant du périmètre", null=True, blank=True)
    valid_from = models.DateField("valide à partir du", null=True, blank=True)
    valid_to = models.DateField("valide jusqu'au", null=True, blank=True)

    objects = RoleAssignmentQuerySet.as_manager()

    class Meta:
        verbose_name = "affectation de rôle"
        verbose_name_plural = "affectations de rôles"
        constraints = [
            models.CheckConstraint(
                condition=(Q(scope_type="") & Q(scope_id__isnull=True))
                | (~Q(scope_type="") & Q(scope_id__isnull=False)),
                name="authz_role_scope_coherent",
                violation_error_message="Un périmètre précis exige un identifiant, et seulement lui.",
            ),
            models.CheckConstraint(
                condition=Q(valid_from__isnull=True)
                | Q(valid_to__isnull=True)
                | Q(valid_to__gte=models.F("valid_from")),
                name="authz_role_period_ordered",
                violation_error_message="La fin de validité précède son début.",
            ),
        ]
        indexes = [models.Index(fields=["user", "department", "role"])]

    def __str__(self) -> str:
        scope = f" [{self.scope_type}]" if self.scope_type else ""
        return f"{self.get_role_display()} · {self.department}{scope}"

    def clean(self) -> None:
        allowed = ROLE_SCOPES.get(self.role, frozenset())
        if self.scope_type not in allowed:
            labels = ", ".join(ScopeType(s).label for s in sorted(allowed))
            raise ValidationError({"scope_type": f"Pour ce rôle, le périmètre doit être : {labels}."})
        if self.scope_type and self.scope_id is None:
            raise ValidationError({"scope_id": "Indiquez l'identifiant du périmètre."})
        if not self.scope_type and self.scope_id is not None:
            raise ValidationError({"scope_id": "Un rôle sur tout le département n'a pas d'identifiant de périmètre."})
