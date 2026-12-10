from django.conf import settings
from django.db import models


class ScopedThing(models.Model):
    """Objet métier factice : rattaché à un département et à un propriétaire (l'étudiant)."""

    department = models.ForeignKey("core.Department", on_delete=models.CASCADE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    title = models.CharField(max_length=100)

    def __str__(self) -> str:
        return self.title


class UnscopedThing(models.Model):
    """Modèle sans fonction de périmètre : ne doit jamais pouvoir être servi."""

    title = models.CharField(max_length=100)

    def __str__(self) -> str:
        return self.title
