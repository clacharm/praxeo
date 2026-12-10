from django.contrib import admin

from .models import FileUpload, StoredFile, Trace, TraceFile


@admin.register(StoredFile)
class StoredFileAdmin(admin.ModelAdmin):
    list_display = ("sha256", "mime", "size", "width", "height", "created_at")
    readonly_fields = ("sha256", "size", "mime", "storage_key", "width", "height", "created_at")


@admin.register(FileUpload)
class FileUploadAdmin(admin.ModelAdmin):
    list_display = ("stored_file", "user", "original_name", "created_at")
    readonly_fields = ("stored_file", "user", "original_name", "created_at")


class TraceFileInline(admin.TabularInline):
    model = TraceFile
    extra = 0
    raw_id_fields = ("stored_file",)


@admin.register(Trace)
class TraceAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "situation", "kind", "context_status", "captured_at", "deleted_at")
    list_filter = ("kind", "context_status", "situation__department")
    search_fields = ("title", "owner__last_name", "owner__first_name")
    raw_id_fields = ("owner", "situation")
    readonly_fields = ("client_uuid", "created_at", "updated_at")
    inlines = [TraceFileInline]
