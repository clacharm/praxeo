from django.contrib import admin
from django.http import HttpRequest

from .models import Connector, SyncRun


@admin.register(Connector)
class ConnectorAdmin(admin.ModelAdmin):
    list_display = ("department", "kind", "base_url", "remote_department", "secret_ref", "enabled")
    list_filter = ("kind", "enabled")


@admin.register(SyncRun)
class SyncRunAdmin(admin.ModelAdmin):
    list_display = ("connector", "started_at", "ended_at", "status", "dry_run", "triggered_by")
    list_filter = ("status", "dry_run")
    readonly_fields = ("connector", "triggered_by", "dry_run", "status", "started_at", "ended_at", "report")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False
