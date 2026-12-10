from django.contrib import admin

from .models import RoleAssignment


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "department", "scope_type", "valid_from", "valid_to")
    list_filter = ("role", "department", "scope_type")
    search_fields = ("user__username", "user__last_name", "user__first_name")
    autocomplete_fields = ("user",)
