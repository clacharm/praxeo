from django.contrib import admin

from .models import AcademicYear, Enrollment, Group, Semester


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("label", "start", "end")


class GroupInline(admin.TabularInline):
    model = Group
    extra = 0


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("__str__", "department", "academic_year", "number", "programme")
    list_filter = ("department", "academic_year", "number")
    inlines = [GroupInline]


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "semester")
    list_filter = ("kind", "semester__department", "semester__academic_year")
    search_fields = ("name",)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "semester", "track", "status", "source", "updated_at")
    list_filter = ("semester", "status", "track", "source")
    search_fields = ("student__last_name", "student__first_name", "student__student_number")
    autocomplete_fields = ("student",)
    filter_horizontal = ("groups",)
