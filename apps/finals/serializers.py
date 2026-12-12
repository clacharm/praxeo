from __future__ import annotations

from typing import Any, cast

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.models import User
from apps.organization.models import Semester
from apps.referentials.models import Competence
from apps.traces.serializers import TraceOwnerSerializer

from .access import can_unlock
from .models import FinalEvent, FinalPart, FinalPortfolio, FinalRequest


def semester_label(semester: Semester) -> str:
    return f"{semester.department.code} S{semester.number} {semester.academic_year.label}"


class FinalCompetenceSerializer(serializers.ModelSerializer[Competence]):
    track = serializers.CharField(source="track.name", default=None, read_only=True, allow_null=True)

    class Meta:
        model = Competence
        fields = ["uuid", "number", "short_name", "name", "track"]
        read_only_fields = fields


class FinalRequestSerializer(serializers.ModelSerializer[FinalRequest]):
    semester = serializers.SlugRelatedField[Semester](
        slug_field="uuid", queryset=Semester.objects.select_related("department", "academic_year")
    )
    semester_label = serializers.SerializerMethodField()
    competences = serializers.SlugRelatedField[Competence](
        slug_field="uuid", many=True, queryset=Competence.objects.all(), write_only=True
    )
    competence_details = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = FinalRequest
        fields = [
            "uuid",
            "semester",
            "semester_label",
            "title",
            "instructions",
            "competences",
            "competence_details",
            "due_at",
            "can_edit",
            "created_at",
        ]
        read_only_fields = ["uuid", "semester_label", "competence_details", "can_edit", "created_at"]

    @extend_schema_field(FinalCompetenceSerializer(many=True))
    def get_competence_details(self, request: FinalRequest) -> list[dict[str, Any]]:
        ordered = sorted(request.competences.all(), key=lambda c: (c.number, c.short_name))
        return list(FinalCompetenceSerializer(ordered, many=True).data)

    def get_semester_label(self, request: FinalRequest) -> str:
        return semester_label(request.semester)

    def get_can_edit(self, request: FinalRequest) -> bool:
        return bool(self.context["request"].user.has_perm("finals.change_finalrequest", request))

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        semester = attrs.get("semester") or (self.instance.semester if self.instance else None)
        if self.instance is not None and semester != self.instance.semester:
            raise serializers.ValidationError({"semester": "Une demande ne change pas de semestre."})
        if "competences" in attrs:
            competences = attrs["competences"]
            if not competences:
                raise serializers.ValidationError({"competences": "Demandez au moins une compétence."})
            if any(c.programme_id != semester.programme_id for c in competences):  # type: ignore[union-attr]
                raise serializers.ValidationError(
                    {"competences": "Ces compétences ne sont pas celles du référentiel du semestre."}
                )
            if self.instance is not None and self.instance.finals.exists():
                current = set(self.instance.competences.values_list("pk", flat=True))
                if {c.pk for c in competences} != current:
                    raise serializers.ValidationError(
                        {"competences": "Des PAÉ finaux sont commencés : les compétences demandées ne changent plus."}
                    )
        attrs["department"] = semester.department  # type: ignore[union-attr]
        return attrs

    def create(self, validated_data: dict[str, Any]) -> FinalRequest:
        validated_data["created_by"] = self.context["request"].user
        return super().create(validated_data)


class FinalRequestRefSerializer(serializers.ModelSerializer[FinalRequest]):
    class Meta:
        model = FinalRequest
        fields = ["uuid", "title", "instructions", "due_at"]
        read_only_fields = fields


class FinalPartSerializer(serializers.ModelSerializer[FinalPart]):
    competence = FinalCompetenceSerializer(read_only=True)

    class Meta:
        model = FinalPart
        fields = ["competence", "order", "text", "updated_at"]
        read_only_fields = fields


class FinalEventSerializer(serializers.ModelSerializer[FinalEvent]):
    author = TraceOwnerSerializer(read_only=True, allow_null=True)

    class Meta:
        model = FinalEvent
        fields = ["kind", "author", "at", "until", "comment"]
        read_only_fields = fields


class FinalPortfolioSerializer(serializers.ModelSerializer[FinalPortfolio]):
    request = FinalRequestRefSerializer(read_only=True)
    student = TraceOwnerSerializer(read_only=True)
    deadline = serializers.DateTimeField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    parts = FinalPartSerializer(many=True, read_only=True)
    events = FinalEventSerializer(many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_unlock = serializers.SerializerMethodField()

    class Meta:
        model = FinalPortfolio
        fields = [
            "uuid",
            "request",
            "student",
            "state",
            "submitted_at",
            "extended_until",
            "deadline",
            "is_open",
            "parts",
            "events",
            "can_edit",
            "can_unlock",
        ]
        read_only_fields = fields

    @property
    def _user(self) -> User:
        return cast(User, self.context["request"].user)

    def get_can_edit(self, final: FinalPortfolio) -> bool:
        return final.is_open and bool(self._user.has_perm("finals.change_finalportfolio", final))

    def get_can_unlock(self, final: FinalPortfolio) -> bool:
        return can_unlock(self._user, final)


class SavePartSerializer(serializers.Serializer[dict[str, Any]]):
    competence = serializers.UUIDField()
    text = serializers.CharField(allow_blank=True, max_length=50000, trim_whitespace=False)


class UnlockSerializer(serializers.Serializer[dict[str, Any]]):
    until = serializers.DateTimeField(help_text="Nouvelle échéance, propre à l'étudiant.")
    comment = serializers.CharField(allow_blank=True, required=False, max_length=2000, default="")


class UnlockStudentSerializer(UnlockSerializer):
    student = serializers.SlugRelatedField[User](slug_field="uuid", queryset=User.objects.all())


class FinalRosterEntrySerializer(serializers.Serializer[dict[str, Any]]):
    student = TraceOwnerSerializer()
    final = serializers.UUIDField(allow_null=True)
    status = serializers.ChoiceField(
        choices=[("not_started", "Pas commencé"), ("draft", "En cours"), ("submitted", "Remis")]
    )
    submitted_at = serializers.DateTimeField(allow_null=True)
    deadline = serializers.DateTimeField()
    late = serializers.BooleanField(help_text="Échéance passée sans remise.")
    can_unlock = serializers.BooleanField()


class FinalTargetSerializer(serializers.Serializer[dict[str, Any]]):
    semester = serializers.UUIDField()
    name = serializers.CharField()
    competences = FinalCompetenceSerializer(many=True)
