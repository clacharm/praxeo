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
        fields = ["uuid", "title", "captured_at"]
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
            "started_on",
            "done_on",
            "baseline_start",
            "baseline_end",
            "baseline_frozen_at",
            "traces",
            "trace_details",
            "can_edit",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "uuid",
            "owner",
            "baseline_start",
            "baseline_end",
            "baseline_frozen_at",
            "trace_details",
            "can_edit",
            "created_at",
            "updated_at",
        ]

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
        self._real_dates(attrs)
        return attrs

    def _real_dates(self, attrs: dict[str, Any]) -> None:
        """Dates réelles : posées au changement de colonne, l'étudiant les corrige ensuite.

        « En cours » pose le début, « fait » ou « piste abandonnée » pose la fin, « à faire » efface les deux.
        """
        today = timezone.localdate()
        status = attrs.get("status", getattr(self.instance, "status", Task.Status.TODO))
        started = attrs.get("started_on", getattr(self.instance, "started_on", None))
        done = attrs.get("done_on", getattr(self.instance, "done_on", None))
        if status != getattr(self.instance, "status", None):
            if "started_on" not in attrs:
                started = None if status == Task.Status.TODO else started
                if status in (Task.Status.DOING, Task.Status.DONE):
                    started = started or today
            if "done_on" not in attrs:
                done = today if status in (Task.Status.DONE, Task.Status.ABANDONED) else None
        errors: dict[str, str] = {}
        if status == Task.Status.TODO and (started or done):
            errors["status"] = "Une tâche à faire n'a pas encore de dates réelles."
        if status in (Task.Status.DOING, Task.Status.DONE) and not started:
            errors["started_on"] = "Indiquez le début réel."
        if status == Task.Status.DOING and done:
            errors["done_on"] = "Une tâche en cours n'a pas encore de fin réelle."
        if status in (Task.Status.DONE, Task.Status.ABANDONED) and not done:
            errors["done_on"] = "Indiquez la fin réelle."
        for name, value in (("started_on", started), ("done_on", done)):
            if value and value > today:
                errors[name] = "Une date réelle ne peut pas être dans le futur."
        if started and done and done < started:
            errors["done_on"] = "La fin réelle ne peut pas précéder le début réel."
        if errors:
            raise serializers.ValidationError(errors)
        attrs["started_on"], attrs["done_on"] = started, done

    def create(self, validated_data: dict[str, Any]) -> Task:
        validated_data["owner"] = self.context["request"].user
        return super().create(validated_data)


class TaskMoveSerializer(serializers.Serializer[dict[str, Any]]):
    """Déplacement d'une carte : sa colonne d'arrivée et son rang dans cette colonne (0 : en haut)."""

    status = serializers.ChoiceField(choices=Task.Status.choices)
    position = serializers.IntegerField(min_value=0)


class FreezePlanSerializer(serializers.Serializer[dict[str, Any]]):
    situation = serializers.SlugRelatedField[Situation](slug_field="uuid", queryset=Situation.objects.all())

    def validate_situation(self, situation: Situation) -> Situation:
        if not can_deposit(cast(User, self.context["request"].user), situation):
            raise serializers.ValidationError("Vous ne suivez pas cette situation.")
        return situation
