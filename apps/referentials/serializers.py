from __future__ import annotations

from rest_framework import serializers

from .models import Competence, EssentialComponent, LearningOutcome, Level, Programme, Track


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
        fields = ["code", "text", "source"]
        read_only_fields = fields


class CompetenceSerializer(serializers.ModelSerializer[Competence]):
    track: serializers.SlugRelatedField[Track] = serializers.SlugRelatedField(
        slug_field="code", read_only=True, allow_null=True
    )
    components = EssentialComponentSerializer(many=True, read_only=True)
    levels = LevelSerializer(many=True, read_only=True)

    class Meta:
        model = Competence
        fields = ["uuid", "number", "track", "short_name", "name", "components", "levels"]
        read_only_fields = fields


class TrackSerializer(serializers.ModelSerializer[Track]):
    class Meta:
        model = Track
        fields = ["uuid", "code", "name"]
        read_only_fields = fields


class ProgrammeSummarySerializer(serializers.ModelSerializer[Programme]):
    class Meta:
        model = Programme
        fields = ["uuid", "code", "name", "version", "status"]
        read_only_fields = fields


class ProgrammeSerializer(serializers.ModelSerializer[Programme]):
    tracks = TrackSerializer(many=True, read_only=True)
    competences = CompetenceSerializer(many=True, read_only=True)

    class Meta:
        model = Programme
        fields = ["uuid", "code", "name", "version", "status", "notice", "tracks", "competences"]
        read_only_fields = fields
