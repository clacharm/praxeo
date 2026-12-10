from django.contrib import admin

from .models import Competence, EssentialComponent, LearningOutcome, Level, Programme, Track


class TrackInline(admin.TabularInline):
    model = Track
    extra = 0


@admin.register(Programme)
class ProgrammeAdmin(admin.ModelAdmin):
    list_display = ("code", "version", "name", "status")
    inlines = [TrackInline]


class ComponentInline(admin.TabularInline):
    model = EssentialComponent
    extra = 0


class LevelInline(admin.TabularInline):
    model = Level
    extra = 0


@admin.register(Competence)
class CompetenceAdmin(admin.ModelAdmin):
    list_display = ("short_name", "number", "track", "programme")
    list_filter = ("programme", "track")
    inlines = [ComponentInline, LevelInline]


@admin.register(LearningOutcome)
class LearningOutcomeAdmin(admin.ModelAdmin):
    list_display = ("code", "text", "level", "source")
    list_filter = ("source", "level__competence")
    search_fields = ("code", "text")
