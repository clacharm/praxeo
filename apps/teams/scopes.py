"""Les équipes d'une situation se voient de qui voit la situation."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.situations.models import Situation


def scope_teams(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    return qs.filter(situation__in=scope_queryset(user, Situation.objects.all()).values("pk"))
