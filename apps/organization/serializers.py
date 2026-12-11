from __future__ import annotations

from rest_framework import serializers

from apps.core.models import User
from apps.core.serializers import UploadField

from .importer import YEAR_RE, ImportReport, RejectedLine
from .models import Enrollment, Group, Semester


class GroupSerializer(serializers.ModelSerializer[Group]):
    class Meta:
        model = Group
        fields = ["uuid", "kind", "name"]
        read_only_fields = fields


class SemesterSerializer(serializers.ModelSerializer[Semester]):
    department = serializers.SlugRelatedField[Semester](slug_field="code", read_only=True)
    academic_year = serializers.SlugRelatedField[Semester](slug_field="label", read_only=True)
    groups = GroupSerializer(many=True, read_only=True)

    class Meta:
        model = Semester
        fields = ["uuid", "department", "academic_year", "number", "programme", "groups"]
        read_only_fields = fields


class StudentSerializer(serializers.ModelSerializer[User]):
    """Étudiant tel que l'équipe le voit. Le NIP n'est jamais exposé."""

    class Meta:
        model = User
        fields = ["uuid", "last_name", "first_name", "email"]
        read_only_fields = fields


class EnrollmentSerializer(serializers.ModelSerializer[Enrollment]):
    student = StudentSerializer(read_only=True)
    semester = serializers.PrimaryKeyRelatedField[Semester](read_only=True)
    track = serializers.SlugRelatedField[Enrollment](slug_field="code", read_only=True, allow_null=True)
    groups = serializers.SlugRelatedField[Group](slug_field="name", many=True, read_only=True)
    semester_label = serializers.SerializerMethodField()

    class Meta:
        model = Enrollment
        fields = ["uuid", "student", "semester", "semester_label", "track", "groups", "status"]
        read_only_fields = fields

    def get_semester_label(self, obj: Enrollment) -> str:
        return f"S{obj.semester.number} · {obj.semester.academic_year}"


class StudentImportRequestSerializer(serializers.Serializer[None]):
    file = UploadField()
    academic_year = serializers.RegexField(YEAR_RE, help_text="Année universitaire, ex. 2026-2027.")
    programme_version = serializers.CharField(required=False, allow_blank=True)
    dry_run = serializers.BooleanField(default=False)
    archive_missing = serializers.BooleanField(default=False)


class RejectedLineSerializer(serializers.Serializer[RejectedLine]):
    line = serializers.IntegerField()
    reasons = serializers.ListField(child=serializers.CharField())


class ImportReportSerializer(serializers.Serializer[ImportReport]):
    dry_run = serializers.BooleanField()
    applied = serializers.BooleanField()
    rows = serializers.IntegerField()
    students_created = serializers.IntegerField()
    students_updated = serializers.IntegerField()
    enrollments_created = serializers.IntegerField()
    enrollments_updated = serializers.IntegerField()
    enrollments_unchanged = serializers.IntegerField()
    enrollments_archived = serializers.IntegerField()
    semesters_created = serializers.IntegerField()
    groups_created = serializers.IntegerField()
    rejected = RejectedLineSerializer(many=True)


class FollowedGroupSerializer(serializers.ModelSerializer[Group]):
    """Groupe suivi, avec son semestre pour le regrouper à l'affichage."""

    semester = serializers.SlugRelatedField[Group](slug_field="uuid", read_only=True)
    semester_label = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ["uuid", "kind", "name", "semester", "semester_label"]
        read_only_fields = fields

    def get_semester_label(self, group: Group) -> str:
        s = group.semester
        return f"S{s.number} · {s.academic_year.label} · {s.department.code}"


class FollowedGroupsWriteSerializer(serializers.Serializer[dict[str, object]]):
    groups = serializers.ListField(child=serializers.UUIDField(), allow_empty=True, max_length=200)
