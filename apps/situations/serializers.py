from __future__ import annotations

from typing import Any, cast

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.organization.models import Enrollment, Group, Semester
from apps.organization.scopes import current_enrollment
from apps.referentials.models import LearningOutcome, ProfessionalSituation, Programme

from .models import Situation

# Types pris en charge par l'API dans la tranche MVP (stages, séances… arrivent en J2).
SUPPORTED_KINDS = (Situation.Kind.SAE, Situation.Kind.PROJECT, Situation.Kind.SERIOUS_GAME, Situation.Kind.PERSONAL)


def origin_of(kind: str) -> str:
    return Situation.Origin.PERSONAL if kind == Situation.Kind.PERSONAL else Situation.Origin.INSTITUTIONAL


class OwnerSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["uuid", "last_name", "first_name"]
        read_only_fields = fields


class OutcomeSummarySerializer(serializers.ModelSerializer[LearningOutcome]):
    class Meta:
        model = LearningOutcome
        fields = ["uuid", "code", "text"]
        read_only_fields = fields


class AudienceGroupSerializer(serializers.ModelSerializer[Group]):
    class Meta:
        model = Group
        fields = ["uuid", "name"]
        read_only_fields = fields


class AudienceSerializer(serializers.Serializer[Any]):
    groups = AudienceGroupSerializer(many=True, read_only=True)
    students = OwnerSerializer(many=True, read_only=True)


class SituationSerializer(serializers.ModelSerializer[Situation]):
    department = serializers.SlugRelatedField[Situation](slug_field="code", read_only=True)
    semester = serializers.PrimaryKeyRelatedField[Semester](
        queryset=Semester.objects.none(), required=False, allow_null=True
    )
    semester_label = serializers.SerializerMethodField()
    owner = OwnerSerializer(read_only=True, allow_null=True)
    targeted_outcomes = serializers.PrimaryKeyRelatedField[LearningOutcome](
        queryset=LearningOutcome.objects.select_related("level__competence"), many=True, required=False
    )
    outcomes = OutcomeSummarySerializer(source="targeted_outcomes", many=True, read_only=True)
    professional_situations = serializers.PrimaryKeyRelatedField[ProfessionalSituation](
        queryset=ProfessionalSituation.objects.select_related("competence"), many=True, required=False
    )
    audience_groups = serializers.PrimaryKeyRelatedField[Group](
        queryset=Group.objects.all(), many=True, required=False, write_only=True
    )
    audience_students = serializers.SlugRelatedField[User](
        slug_field="uuid", queryset=User.objects.all(), many=True, required=False, write_only=True
    )
    audience = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Situation
        fields = [
            "uuid",
            "kind",
            "origin",
            "department",
            "semester",
            "semester_label",
            "owner",
            "title",
            "description",
            "starts_on",
            "ends_on",
            "targeted_outcomes",
            "outcomes",
            "professional_situations",
            "audience_groups",
            "audience_students",
            "audience",
            "can_edit",
        ]
        read_only_fields = [
            "uuid",
            "origin",
            "department",
            "semester_label",
            "owner",
            "outcomes",
            "audience",
            "can_edit",
        ]

    def get_fields(self) -> dict[str, Any]:
        fields = super().get_fields()
        request = self.context.get("request")
        if request is not None:
            # On ne peut rattacher une situation qu'à un semestre visible.
            semester_field = cast(serializers.PrimaryKeyRelatedField[Semester], fields["semester"])
            semester_field.queryset = scope_queryset(request.user, Semester.objects.all())
        return fields

    def get_semester_label(self, obj: Situation) -> str | None:
        return f"S{obj.semester.number} · {obj.semester.academic_year}" if obj.semester else None

    @extend_schema_field(AudienceSerializer(allow_null=True))
    def get_audience(self, obj: Situation) -> dict[str, Any] | None:
        """Public choisi (vide : tout le semestre). Non servi aux étudiants : la liste ne les regarde pas."""
        request = self.context.get("request")
        if obj.is_personal or request is None or request.user.is_student:
            return None
        return AudienceSerializer({"groups": obj.audience_groups.all(), "students": obj.audience_students.all()}).data

    def get_can_edit(self, obj: Situation) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.has_perm("situations.change_situation", obj))

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        instance: Situation | None = self.instance
        kind = attrs.get("kind", instance.kind if instance else None)
        if instance is None and kind not in SUPPORTED_KINDS:
            raise serializers.ValidationError({"kind": "Ce type de situation n'est pas encore pris en charge."})
        if instance is not None and "kind" in attrs:
            if kind not in SUPPORTED_KINDS:
                raise serializers.ValidationError({"kind": "Ce type de situation n'est pas encore pris en charge."})
            if origin_of(kind) != instance.origin:
                raise serializers.ValidationError(
                    {"kind": "Une situation personnelle ne peut pas devenir institutionnelle, ni l'inverse."}
                )

        starts, ends = attrs.get("starts_on"), attrs.get("ends_on")
        if instance is not None:
            starts = attrs.get("starts_on", instance.starts_on)
            ends = attrs.get("ends_on", instance.ends_on)
        if starts and ends and ends < starts:
            raise serializers.ValidationError({"ends_on": "La fin précède le début."})

        programme: Programme
        semester: Semester | None = None
        if origin_of(str(kind)) == Situation.Origin.PERSONAL:
            if attrs.get("semester"):
                raise serializers.ValidationError({"semester": "Une situation personnelle n'a pas de semestre."})
            attrs.pop("semester", None)
            student = cast(User, instance.owner if instance else self.context["request"].user)
            enrollment = current_enrollment(student)
            if enrollment is None:
                raise serializers.ValidationError(
                    "Une situation personnelle exige une inscription en cours dans un département."
                )
            programme = enrollment.semester.programme
            if instance is None:
                attrs.update(owner=student, department=enrollment.semester.department)
        else:
            semester = attrs.get("semester", instance.semester if instance else None)
            if semester is None:
                raise serializers.ValidationError({"semester": "Une situation institutionnelle a un semestre."})
            programme = semester.programme
            attrs["department"] = semester.department

        outcomes = attrs.get("targeted_outcomes", [])
        if any(o.level.competence.programme_id != programme.pk for o in outcomes):
            raise serializers.ValidationError(
                {"targeted_outcomes": "Ces AC n'appartiennent pas au référentiel de la situation."}
            )
        families = attrs.get("professional_situations", [])
        if any(f.competence.programme_id != programme.pk for f in families):
            raise serializers.ValidationError(
                {
                    "professional_situations": "Ces situations professionnelles n'appartiennent pas au référentiel de la situation."
                }
            )
        self._validate_audience(attrs, instance, semester)
        attrs["origin"] = origin_of(str(kind))
        return attrs

    def _validate_audience(self, attrs: dict[str, Any], instance: Situation | None, semester: Semester | None) -> None:
        """Groupes du semestre de la situation, étudiants inscrits à ce semestre ; aucun public si personnelle."""
        groups = attrs.get("audience_groups", list(instance.audience_groups.all()) if instance else [])
        students = attrs.get("audience_students", list(instance.audience_students.all()) if instance else [])
        if semester is None:
            if groups or students:
                raise serializers.ValidationError({"audience_groups": "Une situation personnelle n'a pas de public."})
            return
        if any(g.semester_id != semester.pk for g in groups):
            raise serializers.ValidationError(
                {"audience_groups": "Ces groupes n'appartiennent pas au semestre de la situation."}
            )
        enrolled = set(
            Enrollment.objects.filter(semester=semester, student__in=students).values_list("student_id", flat=True)
        )
        if any(s.pk not in enrolled for s in students):
            raise serializers.ValidationError(
                {"audience_students": "Ces étudiants ne sont pas inscrits au semestre de la situation."}
            )

    def create(self, validated_data: dict[str, Any]) -> Situation:
        validated_data["created_by"] = self.context["request"].user
        return super().create(validated_data)


class TeachersSerializer(serializers.Serializer[Any]):
    """Équipe enseignante d'une situation, et les collègues qu'on peut y ajouter (pour qui la modifie)."""

    teachers = OwnerSerializer(many=True, read_only=True)
    candidates = OwnerSerializer(many=True, read_only=True)


class TeachersWriteSerializer(serializers.Serializer[Any]):
    teachers = serializers.ListField(child=serializers.UUIDField(), allow_empty=True, max_length=50)
