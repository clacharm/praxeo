from __future__ import annotations

from typing import Any, ClassVar

from django.db.models import Model, Prefetch, QuerySet
from rest_framework import mixins, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.serializers import BaseSerializer

from apps.authz.api import ScopedViewSet

from .editing import usages
from .models import (
    Competence,
    EssentialComponent,
    LearningOutcome,
    Level,
    ProfessionalSituation,
    Programme,
    Source,
    Track,
)
from .serializers import (
    CompetenceEditSerializer,
    ComponentEditSerializer,
    LevelEditSerializer,
    OutcomeEditSerializer,
    ProfessionalSituationEditSerializer,
    ProgrammeSerializer,
    ProgrammeSummarySerializer,
    TrackEditSerializer,
)


class ProgrammeViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Référentiels de compétences (lecture)."""

    lookup_field = "uuid"

    def base_queryset(self) -> QuerySet[Any]:
        qs = Programme.objects.all()
        if self.action == "retrieve":
            levels = Level.objects.prefetch_related("outcomes")
            competences = Competence.objects.select_related("track").prefetch_related(
                "components", "professional_situations", Prefetch("levels", queryset=levels)
            )
            qs = qs.prefetch_related("tracks", Prefetch("competences", queryset=competences))
        return qs

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        return ProgrammeSerializer if self.action == "retrieve" else ProgrammeSummarySerializer


class ElementInUse(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "in_use"


class ElementViewSet(ScopedViewSet, mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin):
    """Saisie d'un élément du référentiel par l'administrateur (règles ``referentials.*``).

    Suppression : seulement un ajout local, et seulement s'il n'est relié à rien hors du référentiel.
    """

    model: ClassVar[type[Model]]
    http_method_names = ["post", "patch", "delete"]

    def base_queryset(self) -> QuerySet[Any]:
        return self.model._default_manager.all()

    def perform_destroy(self, instance: Any) -> None:
        if instance.source != Source.LOCAL:
            raise ValidationError(
                {"detail": "Un élément du référentiel national ne se supprime pas ; seul un ajout local peut l'être."}
            )
        used = usages(instance)
        if used:
            raise ElementInUse(
                f"Suppression impossible : cet élément, ou ce qu'il contient, est relié à : {', '.join(used)}. "
                "Retirez d'abord ces liens."
            )
        instance.delete()


def element_viewset(model_: type[Model], serializer: type[BaseSerializer[Any]]) -> type[ElementViewSet]:
    return type(
        f"{model_.__name__}EditViewSet",
        (ElementViewSet,),
        {
            "model": model_,
            "serializer_class": serializer,
            "lookup_field": model_._meta.pk.name,  # uuid, ou id pour une CE
            "__module__": __name__,
            "__doc__": ElementViewSet.__doc__,
        },
    )


TrackEditViewSet = element_viewset(Track, TrackEditSerializer)
CompetenceEditViewSet = element_viewset(Competence, CompetenceEditSerializer)
LevelEditViewSet = element_viewset(Level, LevelEditSerializer)
OutcomeEditViewSet = element_viewset(LearningOutcome, OutcomeEditSerializer)
ComponentEditViewSet = element_viewset(EssentialComponent, ComponentEditSerializer)
ProfessionalSituationEditViewSet = element_viewset(ProfessionalSituation, ProfessionalSituationEditSerializer)
