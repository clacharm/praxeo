from __future__ import annotations

from typing import Any, cast

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.models import User
from apps.situations.models import Situation
from apps.traces.serializers import TraceOwnerSerializer

from .models import Team
from .services import add_members


class TeamSerializer(serializers.ModelSerializer[Team]):
    situation = serializers.SlugRelatedField[Situation](slug_field="uuid", queryset=Situation.objects.all())
    members = serializers.SerializerMethodField()
    new_members = serializers.SlugRelatedField[User](
        slug_field="uuid",
        many=True,
        required=False,
        write_only=True,
        queryset=User.objects.all(),
        help_text="À la création : camarades à ajouter. Un étudiant qui crée l'équipe en fait partie d'office.",
    )
    can_edit = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = ["uuid", "situation", "name", "members", "new_members", "can_edit", "is_mine", "created_at"]
        read_only_fields = ["uuid", "members", "can_edit", "is_mine", "created_at"]
        validators: list[Any] = []  # nom unique par situation : vérifié dans validate (la situation est figée)

    @property
    def _user(self) -> User:
        return cast(User, self.context["request"].user)

    @extend_schema_field(TraceOwnerSerializer(many=True))
    def get_members(self, team: Team) -> list[dict[str, Any]]:
        members = sorted(team.members.all(), key=lambda u: (u.last_name, u.first_name))
        return list(TraceOwnerSerializer(members, many=True).data)

    def get_can_edit(self, team: Team) -> bool:
        return bool(self._user.has_perm("teams.change_team", team))

    def get_is_mine(self, team: Team) -> bool:
        return any(m.pk == self._user.pk for m in team.members.all())

    def validate_situation(self, situation: Situation) -> Situation:
        if self.instance is not None and situation != self.instance.situation:
            raise serializers.ValidationError("Une équipe ne change pas de situation.")
        if situation.is_personal:
            raise serializers.ValidationError("Les équipes ne concernent que les situations institutionnelles.")
        return situation

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        situation = attrs.get("situation") or (self.instance.situation if self.instance else None)
        name = attrs.get("name")
        if name and situation is not None:
            same = Team.objects.filter(situation=situation, name__iexact=name)
            if self.instance is not None:
                same = same.exclude(pk=self.instance.pk)
            if same.exists():
                raise serializers.ValidationError({"name": "Une équipe de cette situation porte déjà ce nom."})
        if self.instance is None:
            members = list(dict.fromkeys(attrs.get("new_members", [])))
            if self._user.is_student and self._user not in members:
                members.insert(0, self._user)
            if not members:
                raise serializers.ValidationError({"new_members": "Choisissez au moins un étudiant."})
            attrs["new_members"] = members
        elif "new_members" in attrs:
            raise serializers.ValidationError({"new_members": "Ajoutez des membres avec l'action dédiée."})
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Team:
        members = validated_data.pop("new_members")
        team = Team.objects.create(created_by=self._user, **validated_data)
        add_members(team, members, self._user)
        return team


class TeamStudentsSerializer(serializers.Serializer[dict[str, Any]]):
    students = serializers.SlugRelatedField[User](slug_field="uuid", many=True, queryset=User.objects.all())


class TeamStudentSerializer(serializers.Serializer[dict[str, Any]]):
    student = serializers.SlugRelatedField[User](slug_field="uuid", queryset=User.objects.all())


class TeamOverviewSerializer(serializers.Serializer[dict[str, Any]]):
    can_manage = serializers.BooleanField(
        help_text="Responsable ou enseignant de la situation : corrige toutes les équipes."
    )
    can_create = serializers.BooleanField(help_text="Peut créer une équipe : qui la gère, ou un étudiant sans équipe.")
    my_team = serializers.UUIDField(allow_null=True)
    teams = TeamSerializer(many=True)
    unassigned = TraceOwnerSerializer(many=True, help_text="Étudiants du public sans équipe.")
