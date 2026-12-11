from django.contrib import admin

from .models import (
    Assessment,
    CriterionAssessment,
    ImprovementAxis,
    OutcomeAssessment,
    Portfolio,
    Positioning,
    Proof,
    ProofTrace,
)


class ProofInline(admin.TabularInline):
    model = Proof
    extra = 0
    fields = ["title", "order"]
    show_change_link = True


class ProofTraceInline(admin.TabularInline):
    model = ProofTrace
    extra = 0
    fields = ["trace", "order"]
    raw_id_fields = ["trace"]


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ["student", "competence", "created_at"]
    list_select_related = ["student", "competence"]
    search_fields = ["student__last_name", "student__student_number", "competence__short_name"]
    raw_id_fields = ["student"]
    inlines = [ProofInline]


@admin.register(Proof)
class ProofAdmin(admin.ModelAdmin):
    list_display = ["title", "portfolio", "order", "updated_at"]
    list_select_related = ["portfolio__student", "portfolio__competence"]
    raw_id_fields = ["portfolio"]
    filter_horizontal = ["outcomes", "components"]
    inlines = [ProofTraceInline]


class OutcomeAssessmentInline(admin.TabularInline):
    model = OutcomeAssessment
    extra = 0
    fields = ["outcome", "level", "comment", "regression"]
    raw_id_fields = ["outcome"]


class CriterionAssessmentInline(admin.TabularInline):
    model = CriterionAssessment
    extra = 0


class ImprovementAxisInline(admin.TabularInline):
    model = ImprovementAxis
    extra = 0
    fields = ["text", "order"]


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ["student", "situation", "published_at", "created_at"]
    list_select_related = ["student", "situation"]
    list_filter = ["published_at"]
    search_fields = ["student__last_name", "student__student_number"]
    raw_id_fields = ["student", "situation", "created_by", "published_by"]
    filter_horizontal = ["assessors"]
    inlines = [OutcomeAssessmentInline, CriterionAssessmentInline, ImprovementAxisInline]


@admin.register(Positioning)
class PositioningAdmin(admin.ModelAdmin):
    list_display = ["student", "outcome", "situation", "value", "created_at"]
    list_select_related = ["student", "outcome", "situation"]
    raw_id_fields = ["student", "outcome", "situation"]
