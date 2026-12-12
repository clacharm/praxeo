from django.contrib import admin

from .models import Team, TeamMember


class TeamMemberInline(admin.TabularInline[TeamMember, Team]):
    model = TeamMember
    fk_name = "team"
    fields = ["student", "added_by", "added_at"]
    readonly_fields = ["added_by", "added_at"]
    raw_id_fields = ["student"]
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin[Team]):
    list_display = ["name", "situation", "created_at"]
    search_fields = ["name", "situation__title"]
    inlines = [TeamMemberInline]
