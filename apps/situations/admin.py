from django.contrib import admin

from .models import Situation


@admin.register(Situation)
class SituationAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "origin", "department", "semester", "owner", "starts_on")
    list_filter = ("origin", "kind", "department", "semester")
    search_fields = ("title", "owner__last_name", "owner__first_name")
    autocomplete_fields = ("owner",)
    filter_horizontal = ("targeted_outcomes",)
    readonly_fields = ("created_by", "created_at", "updated_at")
