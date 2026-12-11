from __future__ import annotations

from typing import Any, ClassVar

from django.db.models import Max, Model
from rest_framework import serializers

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


class LearningOutcomeSerializer(serializers.ModelSerializer[LearningOutcome]):
    class Meta:
        model = LearningOutcome
        fields = ["uuid", "code", "text", "source"]
        read_only_fields = fields


class LevelSerializer(serializers.ModelSerializer[Level]):
    outcomes = LearningOutcomeSerializer(many=True, read_only=True)

    class Meta:
        model = Level
        fields = ["uuid", "number", "name", "source", "outcomes"]
        read_only_fields = fields


class EssentialComponentSerializer(serializers.ModelSerializer[EssentialComponent]):
    class Meta:
        model = EssentialComponent
        fields = ["id", "code", "text", "source"]
        read_only_fields = fields


class ProfessionalSituationSerializer(serializers.ModelSerializer[ProfessionalSituation]):
    class Meta:
        model = ProfessionalSituation
        fields = ["uuid", "code", "text", "source"]
        read_only_fields = fields


class CompetenceSerializer(serializers.ModelSerializer[Competence]):
    track: serializers.SlugRelatedField[Track] = serializers.SlugRelatedField(
        slug_field="code", read_only=True, allow_null=True
    )
    components = EssentialComponentSerializer(many=True, read_only=True)
    professional_situations = ProfessionalSituationSerializer(many=True, read_only=True)
    levels = LevelSerializer(many=True, read_only=True)

    class Meta:
        model = Competence
        fields = [
            "uuid",
            "number",
            "track",
            "short_name",
            "name",
            "source",
            "components",
            "professional_situations",
            "levels",
        ]
        read_only_fields = fields


class TrackSerializer(serializers.ModelSerializer[Track]):
    class Meta:
        model = Track
        fields = ["uuid", "code", "name", "source"]
        read_only_fields = fields


class ProgrammeSummarySerializer(serializers.ModelSerializer[Programme]):
    class Meta:
        model = Programme
        fields = ["uuid", "code", "name", "version", "status"]
        read_only_fields = fields


class ProgrammeSerializer(serializers.ModelSerializer[Programme]):
    tracks = TrackSerializer(many=True, read_only=True)
    competences = CompetenceSerializer(many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Programme
        fields = ["uuid", "code", "name", "version", "status", "notice", "can_edit", "tracks", "competences"]
        read_only_fields = fields

    def get_can_edit(self, obj: Programme) -> bool:
        """Vrai pour l'administrateur du référentiel : il peut le compléter et le corriger."""
        request = self.context.get("request")
        return bool(request and request.user.has_perm("referentials.change_programme", obj))


# --- Saisie par l'administrateur -------------------------------------------------------------

NATIONAL_KEY = "Le repère d'un élément national ne se modifie pas : le prochain import ne le retrouverait plus."


class ElementSerializer(serializers.ModelSerializer[Any]):
    """Ajout ou correction d'un élément du référentiel.

    Un ajout est toujours local. Le parent (référentiel, compétence, niveau) ne change pas après
    la création. Les repères d'un élément national (code, numéro, parcours) ne changent pas :
    l'import national les utilise pour le retrouver.
    """

    parent_field: ClassVar[str]
    keys: ClassVar[tuple[str, ...]] = ("code",)
    duplicate: ClassVar[str] = "Ce code existe déjà ici."
    ordered: ClassVar[bool] = False

    def manager(self) -> Any:
        model: type[Model] = self.Meta.model
        return model._default_manager

    def get_fields(self) -> dict[str, Any]:
        fields = super().get_fields()
        if self.instance is not None:
            fields[self.parent_field].read_only = True
        return fields

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        instance = self.instance
        if instance is not None and instance.source != Source.LOCAL:
            for key in self.keys:
                if key in attrs and attrs[key] != getattr(instance, key):
                    raise serializers.ValidationError({key: NATIONAL_KEY})
        lookup = {f: attrs[f] if f in attrs else getattr(instance, f, None) for f in (self.parent_field, *self.keys)}
        same = self.manager().filter(**lookup)
        if instance is not None:
            same = same.exclude(pk=instance.pk)
        if same.exists():
            raise serializers.ValidationError({self.keys[0]: self.duplicate})
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Any:
        validated_data["source"] = Source.LOCAL
        if self.ordered and "order" not in validated_data:
            siblings = self.manager().filter(**{self.parent_field: validated_data[self.parent_field]})
            validated_data["order"] = (siblings.aggregate(m=Max("order"))["m"] or 0) + 1
        return super().create(validated_data)


class TrackEditSerializer(ElementSerializer):
    parent_field = "programme"
    duplicate = "Ce parcours existe déjà dans le référentiel."

    class Meta:
        model = Track
        fields = ["uuid", "programme", "code", "name", "source"]
        read_only_fields = ["uuid", "source"]
        validators: list[Any] = []


class CompetenceEditSerializer(ElementSerializer):
    parent_field = "programme"
    keys = ("number", "track")
    duplicate = "Ce numéro de compétence existe déjà pour ce parcours (ou pour le tronc commun)."
    track = serializers.PrimaryKeyRelatedField[Track](queryset=Track.objects.all(), allow_null=True, required=False)

    class Meta:
        model = Competence
        fields = ["uuid", "programme", "track", "number", "short_name", "name", "source"]
        read_only_fields = ["uuid", "source"]
        extra_kwargs = {"number": {"min_value": 1}}
        validators: list[Any] = []

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        programme = attrs.get("programme") or getattr(self.instance, "programme", None)
        track = attrs.get("track")
        if track is not None and track.programme_id != getattr(programme, "pk", None):
            raise serializers.ValidationError({"track": "Ce parcours n'appartient pas à ce référentiel."})
        return super().validate(attrs)


class LevelEditSerializer(ElementSerializer):
    parent_field = "competence"
    keys = ("number",)
    duplicate = "Ce niveau existe déjà pour cette compétence."

    class Meta:
        model = Level
        fields = ["uuid", "competence", "number", "name", "source"]
        read_only_fields = ["uuid", "source"]
        extra_kwargs = {"number": {"min_value": 1, "max_value": 3}}
        validators: list[Any] = []


class OutcomeEditSerializer(ElementSerializer):
    parent_field = "level"
    duplicate = "Ce code d'AC existe déjà dans ce niveau."
    ordered = True

    class Meta:
        model = LearningOutcome
        fields = ["uuid", "level", "code", "text", "order", "source"]
        read_only_fields = ["uuid", "source"]
        extra_kwargs = {"order": {"required": False}}
        validators: list[Any] = []


class ComponentEditSerializer(ElementSerializer):
    parent_field = "competence"
    duplicate = "Ce code de CE existe déjà pour cette compétence."

    class Meta:
        model = EssentialComponent
        fields = ["id", "competence", "code", "text", "source"]
        read_only_fields = ["id", "source"]
        validators: list[Any] = []


class ProfessionalSituationEditSerializer(ElementSerializer):
    parent_field = "competence"
    duplicate = "Ce code de situation professionnelle existe déjà pour cette compétence."
    ordered = True

    class Meta:
        model = ProfessionalSituation
        fields = ["uuid", "competence", "code", "text", "order", "source"]
        read_only_fields = ["uuid", "source"]
        extra_kwargs = {"order": {"required": False}}
        validators: list[Any] = []
