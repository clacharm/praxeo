"""Formulaire d'affectation de rôle : le périmètre se choisit dans une liste plutôt que par identifiant."""

from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Model

from apps.organization.models import Group, Semester
from apps.situations.models import Situation

from .models import RoleAssignment
from .roles import ScopeType

# Type de périmètre → (champ du formulaire, fonction qui donne le département de l'objet choisi).
PICKERS: dict[str, tuple[str, Any]] = {
    ScopeType.SEMESTER: ("scope_semester", lambda o: o.department_id),
    ScopeType.GROUP: ("scope_group", lambda o: o.semester.department_id),
    ScopeType.SITUATION: ("scope_situation", lambda o: o.department_id),
}


class RoleAssignmentForm(forms.ModelForm[RoleAssignment]):
    scope_semester = forms.ModelChoiceField(
        Semester.objects.select_related("department", "academic_year"), required=False, label="semestre"
    )
    scope_group = forms.ModelChoiceField(
        Group.objects.select_related("semester__department", "semester__academic_year"),
        required=False,
        label="groupe",
    )
    scope_situation = forms.ModelChoiceField(
        Situation.objects.filter(origin=Situation.Origin.INSTITUTIONAL).select_related("department"),
        required=False,
        label="situation",
    )

    class Meta:
        model = RoleAssignment
        fields = ["user", "role", "department", "scope_type", "scope_semester", "scope_group", "scope_situation"]
        fields += ["scope_id", "valid_from", "valid_to"]
        help_texts = {
            "scope_id": "Rempli d'après le semestre, le groupe ou la situation choisis ; à saisir pour les autres périmètres."
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["scope_id"].required = False
        picker = PICKERS.get(self.instance.scope_type)
        if picker and self.instance.scope_id:
            self.initial[picker[0]] = self.instance.scope_id

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        picker = PICKERS.get(data.get("scope_type", ""))
        if picker is None:
            return data
        field, department_of = picker
        picked: Model | None = data.get(field)
        department = data.get("department")
        if picked is not None:
            if department is not None and department_of(picked) != department.pk:
                self.add_error(field, "Ce périmètre appartient à un autre département.")
            data["scope_id"] = picked.pk
        elif not data.get("scope_id"):
            self.add_error(field, "Choisissez le périmètre.")
        return data
