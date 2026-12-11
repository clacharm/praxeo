from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin[Task]):
    list_display = ["title", "owner", "situation", "status", "planned_end", "done_on"]
    list_filter = ["status"]
    search_fields = ["title", "owner__last_name"]
