from django.contrib import admin

from .models import Portfolio, Proof


class ProofInline(admin.TabularInline):
    model = Proof
    extra = 0
    fields = ["trace", "order"]
    raw_id_fields = ["trace"]
    show_change_link = True


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ["student", "competence", "created_at"]
    list_select_related = ["student", "competence"]
    search_fields = ["student__last_name", "student__student_number", "competence__short_name"]
    raw_id_fields = ["student"]
    inlines = [ProofInline]


@admin.register(Proof)
class ProofAdmin(admin.ModelAdmin):
    list_display = ["trace", "portfolio", "order", "updated_at"]
    list_select_related = ["trace", "portfolio__student", "portfolio__competence"]
    raw_id_fields = ["portfolio", "trace"]
    filter_horizontal = ["outcomes", "components"]
