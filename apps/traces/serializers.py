from __future__ import annotations

from typing import Any, cast

from django.db import transaction
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.core.serializers import UploadField
from apps.organization.scopes import current_enrollment
from apps.pae.services import open_competences, open_level
from apps.referentials.models import EssentialComponent, LearningOutcome, ProfessionalSituation
from apps.situations.models import Situation

from .models import CONTEXT_QUESTIONS, Trace, TraceFile
from .scopes import can_deposit
from .services.storage import UploadRejected, store_upload

MAX_FILES = 10


class TraceContextSerializer(serializers.Serializer[dict[str, str]]):
    """Contextualisation : qui (seul ou en équipe, ma part), quand, quoi, où."""

    who = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")
    when = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")
    what = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")
    where = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class TraceFileSerializer(serializers.ModelSerializer[TraceFile]):
    sha256 = serializers.CharField(source="stored_file.sha256", read_only=True)
    mime = serializers.CharField(source="stored_file.mime", read_only=True)
    size = serializers.IntegerField(source="stored_file.size", read_only=True)
    width = serializers.IntegerField(source="stored_file.width", read_only=True, allow_null=True)
    height = serializers.IntegerField(source="stored_file.height", read_only=True, allow_null=True)

    class Meta:
        model = TraceFile
        fields = ["id", "sha256", "mime", "size", "width", "height", "caption"]
        read_only_fields = ["id", "sha256", "mime", "size", "width", "height"]


class SituationRefSerializer(serializers.ModelSerializer[Situation]):
    class Meta:
        model = Situation
        fields = ["uuid", "title", "kind"]
        read_only_fields = fields


class TraceOwnerSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["uuid", "last_name", "first_name"]
        read_only_fields = fields


class TraceUseSerializer(serializers.Serializer[Any]):
    """Un usage de la trace comme preuve."""

    proof = serializers.UUIDField()
    portfolio = serializers.UUIDField()
    competence = serializers.CharField()


class TraceOutcomeSerializer(serializers.ModelSerializer[LearningOutcome]):
    class Meta:
        model = LearningOutcome
        fields = ["uuid", "code", "text"]
        read_only_fields = fields


class TraceComponentSerializer(serializers.ModelSerializer[EssentialComponent]):
    class Meta:
        model = EssentialComponent
        fields = ["id", "code", "text"]
        read_only_fields = fields


class TraceProfessionalSituationSerializer(serializers.ModelSerializer[ProfessionalSituation]):
    class Meta:
        model = ProfessionalSituation
        fields = ["uuid", "code", "text"]
        read_only_fields = fields


class TraceSerializer(serializers.ModelSerializer[Trace]):
    """Trace telle qu'on la lit."""

    outcomes = TraceOutcomeSerializer(many=True, read_only=True)
    components = TraceComponentSerializer(many=True, read_only=True)
    professional_situations = TraceProfessionalSituationSerializer(many=True, read_only=True)

    situation = SituationRefSerializer(read_only=True)
    owner = TraceOwnerSerializer(read_only=True)
    files = TraceFileSerializer(many=True, read_only=True)
    # « context » est déjà un attribut des serializers DRF : le champ s'appelle contextualization.
    contextualization = TraceContextSerializer(source="context", read_only=True)
    can_edit = serializers.SerializerMethodField()
    uses = serializers.SerializerMethodField()

    class Meta:
        model = Trace
        fields = [
            "uuid",
            "kind",
            "title",
            "body",
            "url",
            "captured_at",
            "situation",
            "owner",
            "outcomes",
            "components",
            "professional_situations",
            "files",
            "contextualization",
            "context_status",
            "created_at",
            "updated_at",
            "can_edit",
            "uses",
        ]
        read_only_fields = fields

    def get_can_edit(self, obj: Trace) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.has_perm("traces.change_trace", obj))

    @extend_schema_field(TraceUseSerializer(many=True))
    def get_uses(self, obj: Trace) -> list[dict[str, Any]]:
        """Où la trace sert de preuve : montré à son propriétaire seulement."""
        request = self.context.get("request")
        if not (request and obj.owner_id == request.user.pk):
            return []
        return [
            {"proof": p.uuid, "portfolio": p.portfolio_id, "competence": p.portfolio.competence.short_name}
            for p in obj.proofs.all()
        ]


class _SituationChoice(serializers.PrimaryKeyRelatedField[Situation]):
    """Situation visible de l'utilisateur, où il peut déposer (sinon 403)."""

    def get_queryset(self) -> Any:
        request = self.context["request"]
        return scope_queryset(request.user, Situation.objects.select_related("department"))

    def to_internal_value(self, data: Any) -> Situation:
        situation = super().to_internal_value(data)
        if not can_deposit(self.context["request"].user, situation):
            raise PermissionDenied("Vous ne pouvez pas déposer de trace dans cette situation.")
        return situation


class _ReferentialLinks(serializers.ModelSerializer[Trace]):
    """Ce que la trace montre : AC, CE et situations professionnelles ouverts pour l'étudiant (ceux de son PAÉ)."""

    outcomes = serializers.PrimaryKeyRelatedField[LearningOutcome](
        many=True, required=False, queryset=LearningOutcome.objects.select_related("level")
    )
    components = serializers.PrimaryKeyRelatedField[EssentialComponent](
        many=True, required=False, queryset=EssentialComponent.objects.all()
    )
    professional_situations = serializers.PrimaryKeyRelatedField[ProfessionalSituation](
        many=True, required=False, queryset=ProfessionalSituation.objects.all()
    )

    def validate_links(self, attrs: dict[str, Any], owner: User) -> None:
        if not any(attrs.get(k) for k in ("outcomes", "components", "professional_situations")):
            return
        enrollment = current_enrollment(owner)
        competences = set(open_competences(enrollment).values_list("pk", flat=True))
        level = open_level(enrollment)
        if any(o.level.competence_id not in competences or o.level.number > level for o in attrs.get("outcomes", [])):
            raise serializers.ValidationError(
                {"outcomes": "Choisissez des AC de votre PAÉ (compétences et niveaux ouverts)."}
            )
        if any(c.competence_id not in competences for c in attrs.get("components", [])):
            raise serializers.ValidationError({"components": "Choisissez des CE des compétences de votre PAÉ."})
        if any(p.competence_id not in competences for p in attrs.get("professional_situations", [])):
            raise serializers.ValidationError(
                {"professional_situations": "Choisissez des situations professionnelles des compétences de votre PAÉ."}
            )


class TraceCreateSerializer(_ReferentialLinks):
    """Dépôt d'une trace (multipart)."""

    situation = _SituationChoice()
    files = serializers.ListField(child=UploadField(), required=False, max_length=MAX_FILES, default=list)

    class Meta:
        model = Trace
        fields = [
            "situation",
            "title",
            "body",
            "url",
            "client_uuid",
            "files",
            "outcomes",
            "components",
            "professional_situations",
        ]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not (attrs.get("body", "").strip() or attrs.get("url") or attrs.get("files")):
            raise serializers.ValidationError("Ajoutez un texte, un lien ou au moins un fichier.")
        self.validate_links(attrs, cast(User, self.context["request"].user))
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Trace:
        user = cast(User, self.context["request"].user)
        uploads = validated_data.pop("files", [])
        links = {k: validated_data.pop(k, []) for k in ("outcomes", "components", "professional_situations")}
        with transaction.atomic():
            trace = Trace.objects.create(owner=user, **validated_data)
            for name, values in links.items():
                getattr(trace, name).set(values)
            for order, upload in enumerate(uploads):
                try:
                    stored = store_upload(upload, user=user)
                except UploadRejected as exc:
                    raise serializers.ValidationError({"files": [f"{upload.name} : {exc}"]}) from exc
                TraceFile.objects.create(trace=trace, stored_file=stored, order=order, caption=upload.name[:255])
            trace.refresh_derived()
            trace.save(update_fields=["kind", "context_status"])
        return trace

    def to_representation(self, instance: Trace) -> dict[str, Any]:
        return TraceSerializer(instance, context=self.context).data


class CaptionSerializer(serializers.Serializer[dict[str, Any]]):
    id = serializers.IntegerField()
    caption = serializers.CharField(max_length=255, allow_blank=True)


class TraceUpdateSerializer(_ReferentialLinks):
    """Modification (JSON) : textes, situation, contextualisation, légendes."""

    situation = _SituationChoice(required=False)
    contextualization = TraceContextSerializer(source="context", required=False)
    captions = CaptionSerializer(many=True, required=False, write_only=True)

    class Meta:
        model = Trace
        fields = [
            "situation",
            "title",
            "body",
            "url",
            "contextualization",
            "captions",
            "outcomes",
            "components",
            "professional_situations",
        ]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        trace = cast(Trace, self.instance)
        body = attrs.get("body", trace.body)
        url = attrs.get("url", trace.url)
        if not (body.strip() or url or trace.files.exists()):
            raise serializers.ValidationError("Ajoutez un texte, un lien ou au moins un fichier.")
        if "context" in attrs:
            attrs["context"] = {q: attrs["context"].get(q, "").strip() for q in CONTEXT_QUESTIONS}
        self.validate_links(attrs, trace.owner)
        return attrs

    def update(self, instance: Trace, validated_data: dict[str, Any]) -> Trace:
        captions = {c["id"]: c["caption"] for c in validated_data.pop("captions", [])}
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            for trace_file in instance.files.filter(pk__in=captions):
                trace_file.caption = captions[trace_file.pk]
                trace_file.save(update_fields=["caption"])
            instance.refresh_derived()
            instance.save(update_fields=["kind", "context_status", "updated_at"])
        return instance

    def to_representation(self, instance: Trace) -> dict[str, Any]:
        return TraceSerializer(instance, context=self.context).data
