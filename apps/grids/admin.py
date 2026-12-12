from django.contrib import admin

from .models import Grid, GridVersion


class GridVersionInline(admin.TabularInline[GridVersion, Grid]):
    model = GridVersion
    extra = 0
    fields = ["number", "note", "created_by", "published_at"]
    readonly_fields = ["number", "note", "created_by", "published_at"]
    can_delete = False


@admin.register(Grid)
class GridAdmin(admin.ModelAdmin[Grid]):
    list_display = ["title", "department", "situation", "author", "is_default"]
    list_filter = ["is_default", "department"]
    search_fields = ["title"]
    inlines = [GridVersionInline]
