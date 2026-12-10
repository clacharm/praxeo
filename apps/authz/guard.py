"""Garde : toute vue de /api/v1/ doit filtrer par périmètre (ou être dispensée et justifiée)."""

from __future__ import annotations

from typing import Any

from django.urls import URLResolver, get_resolver

from .api import UNSCOPED_VIEWS_ALLOWED, ScopedViewSet


def _walk(patterns: list[Any], prefix: str = "") -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []
    for p in patterns:
        if isinstance(p, URLResolver):
            found += _walk(p.url_patterns, prefix + str(p.pattern))
        else:
            found.append((prefix + str(p.pattern), p.callback))
    return found


def unscoped_api_views(urlconf: str | None = None, api_prefix: str = "api/v1/") -> list[str]:
    """Routes de l'API servies par une vue ni filtrée ni dispensée."""
    offenders = []
    for route, callback in _walk(get_resolver(urlconf).url_patterns):
        if not route.startswith(api_prefix):
            continue
        cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
        name = f"{cls.__module__}.{cls.__qualname__}" if cls else repr(callback)
        if cls is not None and issubclass(cls, ScopedViewSet):
            continue
        if name in UNSCOPED_VIEWS_ALLOWED:
            continue
        offenders.append(f"{route} → {name}")
    return offenders
