"""Rôles pédagogiques et périmètres autorisés pour chacun."""

from __future__ import annotations

from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrateur de l'instance"
    DIRECTOR = "director", "Directeur des études"
    SITUATION_LEAD = "situation_lead", "Responsable de situation"
    SITUATION_TEACHER = "situation_teacher", "Enseignant de la situation"
    COMPETENCE_LEAD = "competence_lead", "Responsable de compétence"
    PAE_REFERENT = "pae_referent", "Référent PAÉ"
    PPP_TEACHER = "ppp_teacher", "Enseignant de PPP"
    ACADEMIC_TUTOR = "academic_tutor", "Tuteur universitaire"
    ANIMATOR = "animator", "Animateur"
    JURY_MEMBER = "jury_member", "Membre de jury"


class ScopeType(models.TextChoices):
    DEPARTMENT = "", "Département entier"
    SEMESTER = "semester", "Semestre"
    GROUP = "group", "Groupe"
    SITUATION = "situation", "Situation"
    COMPETENCE = "competence", "Compétence"
    JURY = "jury", "Jury"


# Types de périmètre permis pour chaque rôle. "" = tout le département.
ROLE_SCOPES: dict[str, frozenset[str]] = {
    Role.ADMIN: frozenset({ScopeType.DEPARTMENT}),
    Role.DIRECTOR: frozenset({ScopeType.DEPARTMENT}),
    Role.SITUATION_LEAD: frozenset({ScopeType.SITUATION}),
    Role.SITUATION_TEACHER: frozenset({ScopeType.SITUATION}),
    Role.COMPETENCE_LEAD: frozenset({ScopeType.COMPETENCE}),
    Role.PAE_REFERENT: frozenset({ScopeType.DEPARTMENT, ScopeType.SEMESTER, ScopeType.GROUP}),
    Role.PPP_TEACHER: frozenset({ScopeType.DEPARTMENT, ScopeType.SEMESTER, ScopeType.GROUP}),
    Role.ACADEMIC_TUTOR: frozenset({ScopeType.SITUATION}),
    Role.ANIMATOR: frozenset({ScopeType.SITUATION}),
    Role.JURY_MEMBER: frozenset({ScopeType.JURY}),
}


# Équipe d'une situation : son architecte (qui la modifie) et les enseignants qui la font vivre (évaluent, suivent).
SITUATION_STAFF: tuple[str, ...] = (Role.SITUATION_LEAD, Role.SITUATION_TEACHER)
