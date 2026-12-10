"""Extensions drf-spectacular du projet (chargées par CoreConfig.ready)."""

from __future__ import annotations

from drf_spectacular.authentication import SessionScheme


class Session401Scheme(SessionScheme):
    """Décrit ``SessionAuthentication401`` comme l'authentification par cookie de session."""

    target_class = "apps.core.authentication.SessionAuthentication401"
