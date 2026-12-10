"""Registre des fonctions de périmètre : aucune donnée n'est lue sans filtre."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.db.models import Model, QuerySet

from apps.core.models import User

ScopeFn = Callable[[User, QuerySet[Any]], QuerySet[Any]]

_registry: dict[type[Model], ScopeFn] = {}


class ScopeNotRegistered(LookupError):
    """Le modèle n'a pas de fonction de périmètre : il ne peut pas être servi."""


def register_scope(model: type[Model], fn: ScopeFn) -> ScopeFn:
    """Enregistre la fonction qui restreint ``model`` à ce que l'utilisateur peut voir."""
    _registry[model] = fn
    return fn


def scope_queryset[M: Model](user: Any, qs: QuerySet[M]) -> QuerySet[M]:
    """Applique la fonction de périmètre du modèle. Refus par défaut si elle n'existe pas."""
    fn = _registry.get(qs.model)
    if fn is None:
        raise ScopeNotRegistered(f"Aucune fonction de périmètre pour {qs.model._meta.label}.")
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return qs.none()
    return fn(user, qs)
