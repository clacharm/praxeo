"""Lecture des variables d'environnement.

Aucun secret n'a de valeur par défaut : une variable obligatoire absente lève
``ImproperlyConfigured`` avec un message explicite.
"""

from __future__ import annotations

import os

from django.core.exceptions import ImproperlyConfigured


def env(name: str, default: str | None = None, *, required: bool = False) -> str | None:
    """Renvoie la valeur d'une variable d'environnement.

    Args:
        name: Nom de la variable.
        default: Valeur renvoyée si la variable est absente ou vide.
        required: Si vrai, l'absence de la variable lève une erreur.

    Returns:
        La valeur de la variable, ou ``default``.

    Raises:
        ImproperlyConfigured: Si ``required`` est vrai et que la variable est absente ou vide.
    """
    value = os.environ.get(name, "").strip()
    if value:
        return value
    if required:
        raise ImproperlyConfigured(f"La variable d'environnement {name} est obligatoire.")
    return default


def env_bool(name: str, default: bool = False) -> bool:
    """Renvoie une variable d'environnement interprétée comme un booléen."""
    value = env(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "oui", "on"}


def env_list(name: str, default: list[str] | None = None) -> list[str]:
    """Renvoie une variable d'environnement séparée par des virgules, sous forme de liste."""
    value = env(name)
    if value is None:
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]
