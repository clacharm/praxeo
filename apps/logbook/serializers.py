from __future__ import annotations

from typing import Any, cast

from django.utils import timezone
from rest_framework import serializers

from apps.core.models import User
from apps.situations.models import Situation
from apps.teams.models import Team
from apps.traces.models import Trace
from apps.traces.scopes import can_deposit
from apps.traces.serializers import TraceOwnerSerializer

from .boards import board_members, team_of
from .models import Task


class TaskTraceSerializer(serializers.ModelSerializer[Trace]):
    owner = TraceOwnerSerializer(read_only=True)

    class Meta:
        model = Trace
        fields = ["uuid", "title", "captured_at", "owner"]
        read_only_fields = fields


class TaskTeamSerializer(serializers.ModelSerializer[Team]):
    class Meta:
        model = Team
        fields = ["uuid", "name"]
        read_only_fields = fields


class TaskSerializer(serializers.ModelSerializer[Task]):
    situation = serializers.SlugRelatedField[Situation](slug_field="uuid", queryset=Situation.objects.all())
    owner = serializers.SlugRelatedField[User](slug_field="uuid", read_only=True)
    traces = serializers.SlugRelatedField[Trace](
        slug_field="uuid", many=True, required=False, queryset=Trace.objects.alive()
    )
    trace_details = TaskTraceSerializer(source="traces", many=True, read_only=True)
    team = TaskTeamSerializer(read_only=True, allow_null=True)
    assignees = serializers.SlugRelatedField[User](
        slug_field="uuid",
        many=True,
        required=False,
        queryset=User.objects.all(),
        help_text="Qui s'en charge : des membres de l'équipe. Par défaut, l'auteur de la tâche.",
    )
    assignee_details = TraceOwnerSerializer(source="assignees", many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "uuid",
            "situation",
            "owner",
            "team",
            "assignees",
            "assignee_details",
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
            "team",
            "assignee_details",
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
        # Chacun rattache ses propres traces ; celles des coéquipiers déjà rattachées restent.
        already = set(self.instance.traces.values_list("pk", flat=True)) if self.instance else set()
        for trace in attrs.get("traces", []):
            mine = trace.owner_id == user.pk and trace.situation_id == getattr(situation, "pk", None)
            if not mine and trace.pk not in already:
                raise serializers.ValidationError(
                    {"traces": "Seules vos traces de cette situation peuvent y être rattachées."}
                )
        if "assignees" in attrs:
            if self.instance is not None:
                members = board_members(self.instance)
            else:
                team = team_of(user, situation) if situation is not None else None
                members = list(team.members.all()) if team is not None else [user]
            if any(a not in members for a in attrs["assignees"]):
                raise serializers.ValidationError(
                    {"assignees": "Seuls les membres de l'équipe peuvent se charger d'une tâche."}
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
        user = self.context["request"].user
        validated_data["owner"] = user
        validated_data["team"] = team_of(user, validated_data["situation"])
        validated_data.setdefault("assignees", [user])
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
