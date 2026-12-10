"""Routes de l'API du socle (``/api/v1/``)."""

from __future__ import annotations

from django.urls import path

from apps.core.api import MeView
from apps.core.views import HealthView

urlpatterns = [
    path("health", HealthView.as_view(), name="health"),
    path("me", MeView.as_view(), name="me"),
]
