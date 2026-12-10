from django.contrib import admin

from apps.organization.models import Group, Semester
from apps.situations.models import Situation

from .forms import RoleAssignmentForm
from .models import RoleAssignment
from .roles import ScopeType


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(admin.ModelAdmin):
    form = RoleAssignmentForm
    list_display = ("user", "role", "department", "scope_label", "valid_from", "valid_to")
    list_filter = ("role", "department", "scope_type")
    search_fields = ("user__username", "user__last_name", "user__first_name")
    autocomplete_fields = ("user",)

    @admin.display(description="périmètre")
    def scope_label(self, obj: RoleAssignment) -> str:
        target: Semester | Group | Situation | None = None
        if obj.scope_type == ScopeType.SEMESTER:
            target = Semester.objects.filter(pk__in=[obj.scope_id]).first()
        elif obj.scope_type == ScopeType.GROUP:
            target = Group.objects.filter(pk__in=[obj.scope_id]).first()
        elif obj.scope_type == ScopeType.SITUATION:
            target = Situation.objects.filter(pk__in=[obj.scope_id]).first()
        else:
            return obj.get_scope_type_display() + (f" {obj.scope_id}" if obj.scope_id else "")
        return str(target) if target else f"{obj.get_scope_type_display()} introuvable"
