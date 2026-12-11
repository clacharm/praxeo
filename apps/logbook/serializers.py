from __future__ import annotations

from typing import Any, cast

from django.utils import timezone
from rest_framework import serializers

from apps.core.models import User
from apps.situations.models import Situation
from apps.traces.models import Trace
from apps.traces.scopes import can_deposit

from .models import Task


class TaskTraceSerializer(serializers.ModelSerializer[Trace]):
    class Meta:
        model = Trace
        fields = ["uuid", "title"]
        read_only_fields = fields


class TaskSerializer(serializers.ModelSerializer[Task]):
    situation = serializers.SlugRelatedField[Situation](slug_field="uuid", queryset=Situation.objects.all())
    owner = serializers.SlugRelatedField[User](slug_field="uuid", read_only=True)
    traces = serializers.SlugRelatedField[Trace](
        slug_field="uuid", many=True, required=False, queryset=Trace.objects.alive()
    )
    trace_details = TaskTraceSerializer(source="traces", many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "uuid",
            "situation",
            "owner",
            "title",
            "notes",
            "status",
            "order",
            "planned_start",
            "planned_end",
            "done_on",
            "traces",
            "trace_details",
            "can_edit",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["uuid", "owner", "done_on", "trace_details", "can_edit", "created_at", "updated_at"]

    def get_can_edit(self, task: Task) -> bool:
        return bool(self.context["request"].user.has_perm("logbook.change_task", task))

    def validate_situation(self, situation: Situation) -> Situation:
        if self.instance is not None and situation != self.instance.situation:
            raise serializers.ValidationError("Une tâche ne change pas de situation.")
        user = cast(User, self.context["request"].user)
        if self.instance is None and not can_deposit(user, situation):
            raise serializers.ValidationError("Vous ne suivez pas cette situation.")
        return situation

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = self.context["request"].user
        situation = attrs.get("situation") or (self.instance.situation if self.instance else None)
        for trace in attrs.get("traces", []):
            if trace.owner_id != user.pk or trace.situation_id != getattr(situation, "pk", None):
                raise serializers.ValidationError(
                    {"traces": "Seules vos traces de cette situation peuvent y être rattachées."}
                )
        start = attrs.get("planned_start", getattr(self.instance, "planned_start", None))
        end = attrs.get("planned_end", getattr(self.instance, "planned_end", None))
        if start and end and end < start:
            raise serializers.ValidationError({"planned_end": "La fin prévue ne peut pas précéder le début prévu."})
        # Date de fin réelle : posée quand la tâche passe à « fait », retirée si elle en sort.
        if "status" in attrs:
            if attrs["status"] == Task.Status.DONE:
                attrs["done_on"] = getattr(self.instance, "done_on", None) or timezone.localdate()
            else:
                attrs["done_on"] = None
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Task:
        validated_data["owner"] = self.context["request"].user
        return super().create(validated_data)
