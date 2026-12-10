from django.contrib import admin

from .models import FileUpload, StoredFile


@admin.register(StoredFile)
class StoredFileAdmin(admin.ModelAdmin):
    list_display = ("sha256", "mime", "size", "width", "height", "created_at")
    readonly_fields = ("sha256", "size", "mime", "storage_key", "width", "height", "created_at")


@admin.register(FileUpload)
class FileUploadAdmin(admin.ModelAdmin):
    list_display = ("stored_file", "user", "original_name", "created_at")
    readonly_fields = ("stored_file", "user", "original_name", "created_at")
