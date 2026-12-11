"""Saisie du référentiel dans le site : qui peut modifier, et ce qu'une suppression casserait."""

from __future__ import annotations

from typing import Any

import rules
from django.db import router
from django.db.models import Model
from django.db.models.deletion import Collector, ProtectedError, RestrictedError

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import User

from .models import Competence, EssentialComponent, LearningOutcome, Level, ProfessionalSituation, Programme, Track


def programme_of(obj: Any) -> Programme | None:
    """Référentiel auquel appartient un élément (parcours, compétence, niveau, AC, CE, situation pro)."""
    if isinstance(obj, Programme):
        return obj
    if isinstance(obj, Track | Competence):
        return obj.programme
    if isinstance(obj, EssentialComponent | ProfessionalSituation | Level):
        return obj.competence.programme
    if isinstance(obj, LearningOutcome):
        return obj.level.competence.programme
    return None


@rules.predicate
def administers_referential(user: User, obj: Any) -> bool:
    """Super-utilisateur, ou rôle « admin » en vigueur dans le département qui porte le code du référentiel."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    programme = programme_of(obj)
    if programme is None:
        return False
    return bool(
        RoleAssignment.objects.active().filter(user=user, role=Role.ADMIN, department__code=programme.code).exists()
    )


def _label(model: type[Model]) -> str:
    """Nom lisible d'un modèle ; pour une table de liaison, celui du modèle relié hors référentiel."""
    if model._meta.auto_created:  # table de liaison : elle relie toujours un modèle d'une autre application
        model = next(
            f.related_model
            for f in model._meta.get_fields()
            if f.related_model is not None and f.related_model._meta.app_label != "referentials"
        )
    return str(model._meta.verbose_name_plural)


def usages(obj: Model) -> list[str]:
    """Ce qui, hors du référentiel, serait supprimé ou délié avec ``obj`` (et ses éléments) : vide si rien."""
    collector = Collector(using=router.db_for_write(type(obj)), origin=obj)
    try:
        collector.collect([obj])
    except (ProtectedError, RestrictedError) as exc:
        blocking = exc.protected_objects if isinstance(exc, ProtectedError) else exc.restricted_objects
        return sorted({_label(type(o)) for o in blocking})
    used = {_label(model) for model, objs in collector.data.items() if objs and model._meta.app_label != "referentials"}
    used |= {
        _label(qs.model) for qs in collector.fast_deletes if qs.model._meta.app_label != "referentials" and qs.exists()
    }
    return sorted(used)
