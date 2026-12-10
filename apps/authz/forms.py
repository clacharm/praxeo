"""Formulaire d'affectation de rôle : le périmètre se choisit dans une liste plutôt que par identifiant."""

from __future__ import annotations

from typing import Any

from django import forms

from apps.organization.models import Group, Semester

from .models import RoleAssignment
from .roles import ScopeType


class RoleAssignmentForm(forms.ModelForm[RoleAssignment]):
    scope_semester = forms.ModelChoiceField(
        Semester.objects.select_related("department", "academic_year"), required=False, label="semestre"
    )
    scope_group = forms.ModelChoiceField(
        Group.objects.select_related("semester__department", "semester__academic_year"),
        required=False,
        label="groupe",
    )

    class Meta:
        model = RoleAssignment
        fields = ["user", "role", "department", "scope_type", "scope_semester", "scope_group", "scope_id"]
        fields += ["valid_from", "valid_to"]
        help_texts = {
            "scope_id": "Rempli d'après le semestre ou le groupe choisi ; à saisir pour les autres périmètres."
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["scope_id"].required = False
        instance = self.instance
        if instance.scope_type == ScopeType.SEMESTER and instance.scope_id:
            self.initial["scope_semester"] = instance.scope_id
        elif instance.scope_type == ScopeType.GROUP and instance.scope_id:
            self.initial["scope_group"] = instance.scope_id

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        scope_type = data.get("scope_type")
        department = data.get("department")
        picked: Semester | Group | None = None
        if scope_type == ScopeType.SEMESTER:
            picked = data.get("scope_semester")
            field, owner = "scope_semester", (picked.department_id if picked else None)
        elif scope_type == ScopeType.GROUP:
            picked = data.get("scope_group")
            field, owner = "scope_group", (picked.semester.department_id if isinstance(picked, Group) else None)
        if picked is not None:
            if department is not None and owner != department.pk:
                self.add_error(field, "Ce périmètre appartient à un autre département.")
            data["scope_id"] = picked.pk
        elif scope_type in (ScopeType.SEMESTER, ScopeType.GROUP) and not data.get("scope_id"):
            self.add_error(
                "scope_semester" if scope_type == ScopeType.SEMESTER else "scope_group", "Choisissez le périmètre."
            )
        return data
