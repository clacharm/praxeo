from __future__ import annotations

from rest_framework import serializers

from .models import User


class MeSerializer(serializers.ModelSerializer[User]):
    """Utilisateur connecté. Le numéro étudiant (NIP) n'est jamais exposé."""

    is_student = serializers.BooleanField(read_only=True)
    departments = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["uuid", "username", "first_name", "last_name", "email", "is_student", "departments"]
        read_only_fields = fields

    def get_departments(self, user: User) -> list[str]:
        # Les départements découlent des rôles (story J0-05).
        return []
