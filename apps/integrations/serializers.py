from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.organization.serializers import ImportReportSerializer

from .models import Connector, SyncRun


class SyncedFormSemesterSerializer(serializers.Serializer[dict[str, Any]]):
    title = serializers.CharField()
    semester = serializers.IntegerField()
    year = serializers.CharField()
    students = serializers.IntegerField()
    track = serializers.CharField(allow_null=True)


class SkippedStudentSerializer(serializers.Serializer[dict[str, Any]]):
    student = serializers.CharField()
    reasons = serializers.ListField(child=serializers.CharField())


class SyncReportSerializer(ImportReportSerializer):
    formsemestres = SyncedFormSemesterSerializer(many=True)
    skipped = SkippedStudentSerializer(many=True)
    warnings = serializers.ListField(child=serializers.CharField())
    error = serializers.CharField(required=False)


class SyncRunSerializer(serializers.ModelSerializer[SyncRun]):
    connector = serializers.UUIDField(source="connector_id", read_only=True)
    triggered_by = serializers.SerializerMethodField()
    report = serializers.SerializerMethodField()

    class Meta:
        model = SyncRun
        fields = ["uuid", "connector", "triggered_by", "dry_run", "status", "started_at", "ended_at", "report"]
        read_only_fields = fields

    def get_triggered_by(self, obj: SyncRun) -> str | None:
        return obj.triggered_by.get_full_name() if obj.triggered_by else None

    @extend_schema_field(SyncReportSerializer(allow_null=True))
    def get_report(self, obj: SyncRun) -> dict[str, Any] | None:
        if obj.status == SyncRun.Status.RUNNING:
            return None
        return dict(SyncReportSerializer(obj.report).data)


class ConnectorSerializer(serializers.ModelSerializer[Connector]):
    department = serializers.SlugRelatedField[Connector](slug_field="code", read_only=True)
    credentials_present = serializers.SerializerMethodField(help_text="Identifiants présents dans l'environnement.")
    last_run = serializers.SerializerMethodField()
    can_sync = serializers.SerializerMethodField()

    class Meta:
        model = Connector
        fields = [
            "uuid",
            "department",
            "kind",
            "base_url",
            "remote_department",
            "enabled",
            "credentials_present",
            "last_run",
            "can_sync",
        ]
        read_only_fields = fields

    def get_credentials_present(self, obj: Connector) -> bool:
        return obj.credentials() is not None

    @extend_schema_field(SyncRunSerializer(allow_null=True))
    def get_last_run(self, obj: Connector) -> dict[str, Any] | None:
        run = obj.runs.select_related("triggered_by").first()
        return dict(SyncRunSerializer(run).data) if run else None

    def get_can_sync(self, obj: Connector) -> bool:
        request = self.context.get("request")
        return bool(request and obj.enabled and request.user.has_perm("integrations.change_connector", obj))


class SyncRequestSerializer(serializers.Serializer[dict[str, Any]]):
    dry_run = serializers.BooleanField(default=False, help_text="Lire ScoDoc et compter sans rien écrire.")
