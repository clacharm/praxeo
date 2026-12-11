from rest_framework.routers import SimpleRouter

from . import api

router = SimpleRouter()
router.register("programmes", api.ProgrammeViewSet, basename="programme")
# Saisie par l'administrateur : création (POST), correction (PATCH), suppression d'un ajout local (DELETE).
router.register("referential/tracks", api.TrackEditViewSet, basename="referential-track")
router.register("referential/competences", api.CompetenceEditViewSet, basename="referential-competence")
router.register("referential/levels", api.LevelEditViewSet, basename="referential-level")
router.register("referential/outcomes", api.OutcomeEditViewSet, basename="referential-outcome")
router.register("referential/components", api.ComponentEditViewSet, basename="referential-component")
router.register(
    "referential/professional-situations",
    api.ProfessionalSituationEditViewSet,
    basename="referential-professional-situation",
)

urlpatterns = router.urls
