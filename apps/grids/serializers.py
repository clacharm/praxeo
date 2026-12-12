from __future__ import annotations

from typing import Any, cast

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.authz.scoping import scope_queryset
from apps.core.models import Department, User
from apps.situations.models import Situation
from apps.traces.serializers import SituationRefSerializer, TraceOwnerSerializer

from .content import GridContentSerializer, clean_content
from .models import Grid, GridVersion
from .rules import can_edit_grid
from .services import first_version, outcome_codes


class GridVersionSummarySerializer(serializers.ModelSerializer[GridVersion]):
    """Une ligne de l'historique : numéro, état, dates, auteurs, ce qui change."""

    created_by = TraceOwnerSerializer(read_only=True, allow_null=True)
    published_by = TraceOwnerSerializer(read_only=True, allow_null=True)

    class Meta:
        model = GridVersion
        fields = ["uuid", "number", "note", "created_by", "created_at", "published_at", "published_by"]
        read_only_fields = fields


class GridDerivedFromSerializer(serializers.Serializer[dict[str, Any]]):
    grid = serializers.UUIDField()
    title = serializers.CharField()
    version = serializers.UUIDField()
    number = serializers.IntegerField()


class GridSerializer(serializers.ModelSerializer[Grid]):
    """Une grille, avec l'historique de ses versions. À la création : son département, ou la SAÉ pour laquelle on la
    dérive, et la version publiée dont elle part (``from_version``), sinon elle part vide."""

    department = serializers.SlugRelatedField[Department](
        slug_field="uuid", queryset=Department.objects.all(), required=False
    )
    situation = serializers.SlugRelatedField[Situation](
        slug_field="uuid", queryset=Situation.objects.all(), required=False, allow_null=True
    )
    situation_detail = SituationRefSerializer(source="situation", read_only=True, allow_null=True)
    from_version = serializers.SlugRelatedField[GridVersion](
        slug_field="uuid",
        queryset=GridVersion.objects.filter(published_at__isnull=False),
        required=False,
        write_only=True,
        help_text="Version publiée dont la nouvelle grille recopie le contenu.",
    )
    author = TraceOwnerSerializer(read_only=True, allow_null=True)
    derived_from = serializers.SerializerMethodField()
    versions = GridVersionSummarySerializer(many=True, read_only=True)
    current_version = serializers.SerializerMethodField(help_text="Dernière version publiée.")
    draft_version = serializers.SerializerMethodField(help_text="Version en brouillon, s'il y en a une.")
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = Grid
        fields = [
            "uuid",
            "department",
            "situation",
            "situation_detail",
            "from_version",
            "title",
            "description",
            "author",
            "is_default",
            "derived_from",
            "versions",
            "current_version",
            "draft_version",
            "can_edit",
            "can_delete",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["uuid", "author", "is_default", "created_at", "updated_at"]
        # La contrainte « une grille par défaut par département » ne concerne pas la saisie (is_default est en
        # lecture seule) : sans cela, DRF exigerait le département même quand la SAÉ le donne.
        validators: list[object] = []

    def _user(self) -> User:
        return cast(User, self.context["request"].user)

    @extend_schema_field(GridDerivedFromSerializer(allow_null=True))
    def get_derived_from(self, grid: Grid) -> dict[str, Any] | None:
        source = grid.derived_from
        if source is None:
            return None
        return {"grid": source.grid_id, "title": source.grid.title, "version": source.pk, "number": source.number}

    def _versions(self, grid: Grid) -> list[GridVersion]:
        return list(grid.versions.all())

    @extend_schema_field(serializers.UUIDField(allow_null=True))
    def get_current_version(self, grid: Grid) -> Any:
        published = [v for v in self._versions(grid) if not v.is_draft]
        return published[-1].pk if published else None

    @extend_schema_field(serializers.UUIDField(allow_null=True))
    def get_draft_version(self, grid: Grid) -> Any:
        drafts = [v for v in self._versions(grid) if v.is_draft]
        return drafts[-1].pk if drafts else None

    def get_can_edit(self, grid: Grid) -> bool:
        return can_edit_grid(self._user(), grid)

    def get_can_delete(self, grid: Grid) -> bool:
        return bool(self._user().has_perm("grids.delete_grid", grid))

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if self.instance is not None:
            for name in ("department", "situation", "from_version"):
                attrs.pop(name, None)  # une grille ne change ni de département, ni de SAÉ, ni d'origine
            return attrs
        situation = attrs.get("situation")
        if situation is not None:
            attrs["department"] = situation.department
        elif attrs.get("department") is None:
            raise serializers.ValidationError({"department": "Indiquez le département de la grille."})
        source = attrs.get("from_version")
        if source is not None and not scope_queryset(self._user(), GridVersion.objects.filter(pk=source.pk)).exists():
            raise serializers.ValidationError({"from_version": "Version introuvable."})
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Grid:
        source = validated_data.pop("from_version", None)
        grid = Grid.objects.create(author=self._user(), derived_from=source, **validated_data)
        first_version(grid, self._user(), source)
        return grid


class GridVersionSerializer(serializers.ModelSerializer[GridVersion]):
    """Une version, avec tout son contenu : un brouillon se modifie, une version publiée se lit."""

    grid = serializers.SlugRelatedField[Grid](slug_field="uuid", read_only=True)
    grid_title = serializers.CharField(source="grid.title", read_only=True)
    content = GridContentSerializer()
    created_by = TraceOwnerSerializer(read_only=True, allow_null=True)
    published_by = TraceOwnerSerializer(read_only=True, allow_null=True)
    previous = serializers.SerializerMethodField(help_text="Version précédente, pour lire ce qui change.")
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = GridVersion
        fields = [
            "uuid",
            "grid",
            "grid_title",
            "number",
            "content",
            "note",
            "created_by",
            "created_at",
            "published_at",
            "published_by",
            "previous",
            "can_edit",
        ]
        read_only_fields = ["uuid", "number", "created_at", "published_at"]

    @extend_schema_field(serializers.UUIDField(allow_null=True))
    def get_previous(self, version: GridVersion) -> Any:
        before = version.grid.versions.filter(number__lt=version.number).order_by("-number").first()
        return before.pk if before else None

    def get_can_edit(self, version: GridVersion) -> bool:
        return bool(self.context["request"].user.has_perm("grids.change_gridversion", version))

    def validate_content(self, value: Any) -> dict[str, Any]:
        version = cast(GridVersion, self.instance)  # pas de création directe : une version naît d'une grille
        return clean_content(self.initial_data["content"], outcome_codes(version.grid.department))

    def update(self, instance: GridVersion, validated_data: dict[str, Any]) -> GridVersion:
        for name, value in validated_data.items():
            setattr(instance, name, value)
        instance.save()
        return instance
