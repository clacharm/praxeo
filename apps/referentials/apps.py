from django.apps import AppConfig


class ReferentialsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.referentials"
    label = "referentials"
    verbose_name = "Référentiels de compétences"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from . import rules  # noqa: F401  (enregistre les règles)
        from .models import (
            Competence,
            EssentialComponent,
            LearningOutcome,
            Level,
            ProfessionalSituation,
            Programme,
            Track,
        )

        # Donnée de référence : lisible par tout utilisateur connecté.
        for model in (Programme, Track, Competence, Level, LearningOutcome, EssentialComponent, ProfessionalSituation):
            register_scope(model, lambda user, qs: qs)
