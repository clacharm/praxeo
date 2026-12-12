from __future__ import annotations

from typing import Any, cast

from django.db.models import Max
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.authz.scoping import scope_queryset
from apps.referentials.models import Competence, EssentialComponent, LearningOutcome
from apps.situations.models import Situation
from apps.traces.models import Trace
from apps.traces.serializers import SituationRefSerializer, TraceOwnerSerializer, TraceSerializer

from .models import (
    PROOF_REVIEW_DECISIONS,
    PROVE_QUESTIONS,
    Level,
    Portfolio,
    Positioning,
    Proof,
    ProofEvent,
    ProofTrace,
    RegressionDecision,
)
from .proofs import proof_strength
from .services import open_outcomes, outcome_progress, student_level


class ProofAnalysisSerializer(serializers.Serializer[dict[str, str]]):
    """Analyse « prouver » : pourquoi c'est de qualité, comment je m'y suis pris, ce qui montre que c'est moi."""

    why = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")
    how = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")
    mine = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")


class CompetenceRefSerializer(serializers.ModelSerializer[Competence]):
    class Meta:
        model = Competence
        fields = ["uuid", "number", "short_name", "name"]
        read_only_fields = fields


class OutcomeRefSerializer(serializers.ModelSerializer[LearningOutcome]):
    level = serializers.IntegerField(source="level.number", read_only=True)

    class Meta:
        model = LearningOutcome
        fields = ["uuid", "code", "text", "level"]
        read_only_fields = fields


class ComponentRefSerializer(serializers.ModelSerializer[EssentialComponent]):
    class Meta:
        model = EssentialComponent
        fields = ["id", "code", "text"]
        read_only_fields = fields


class PortfolioSerializer(serializers.ModelSerializer[Portfolio]):
    """PAÉ dans une liste : compétence, niveau ouvert et compteurs."""

    student = TraceOwnerSerializer(read_only=True)
    competence = CompetenceRefSerializer(read_only=True)
    level = serializers.SerializerMethodField()
    proof_count = serializers.SerializerMethodField()
    complete_count = serializers.SerializerMethodField()
    validated_count = serializers.SerializerMethodField()
    outcome_count = serializers.SerializerMethodField()
    proven_outcome_count = serializers.SerializerMethodField()

    class Meta:
        model = Portfolio
        fields = [
            "uuid",
            "student",
            "competence",
            "level",
            "proof_count",
            "complete_count",
            "validated_count",
            "outcome_count",
            "proven_outcome_count",
        ]
        read_only_fields = fields

    def _proofs(self, obj: Portfolio) -> list[Proof]:
        return [p for p in obj.proofs.all() if p.alive_traces()]

    def get_level(self, obj: Portfolio) -> int:
        # Niveau ouvert de l'étudiant, calculé une fois par réponse (liste comprise).
        levels: dict[int, int] = self.root.__dict__.setdefault("_pae_levels", {})
        if obj.student_id not in levels:
            levels[obj.student_id] = student_level(obj.student)
        return levels[obj.student_id]

    def get_proof_count(self, obj: Portfolio) -> int:
        return len(self._proofs(obj))

    def get_complete_count(self, obj: Portfolio) -> int:
        return sum(p.status == Proof.Status.COMPLETE for p in self._proofs(obj))

    def get_validated_count(self, obj: Portfolio) -> int:
        return sum(p.state == Proof.State.VALIDATED for p in self._proofs(obj))

    def _open_outcome_ids(self, obj: Portfolio) -> set[Any]:
        cache: dict[Any, set[Any]] = self.root.__dict__.setdefault("_pae_outcomes", {})
        if obj.pk not in cache:
            cache[obj.pk] = set(open_outcomes(obj, self.get_level(obj)).values_list("pk", flat=True))
        return cache[obj.pk]

    def get_outcome_count(self, obj: Portfolio) -> int:
        return len(self._open_outcome_ids(obj))

    def get_proven_outcome_count(self, obj: Portfolio) -> int:
        """AC ouverts qu'au moins une preuve validée vise : une preuve n'atteste qu'une fois validée."""
        proven = {o.pk for p in self._proofs(obj) if p.state == Proof.State.VALIDATED for o in p.outcomes.all()}
        return len(proven & self._open_outcome_ids(obj))


class AssessedSerializer(serializers.Serializer[dict[str, Any]]):
    """Une évaluation publiée d'un AC : niveau, date, lieu."""

    level = serializers.ChoiceField(choices=Level.choices)
    date = serializers.DateTimeField()
    situation = serializers.CharField(allow_null=True)
    regression = serializers.BooleanField()
    regression_decision = serializers.ChoiceField(choices=RegressionDecision.choices, allow_blank=True)


class PositionedSerializer(serializers.Serializer[dict[str, Any]]):
    value = serializers.ChoiceField(choices=Positioning.Value.choices)
    date = serializers.DateTimeField()
    situation = serializers.CharField(allow_null=True)


class OutcomeTraceSerializer(serializers.Serializer[dict[str, Any]]):
    """Une trace reliée à un AC, dans le PAÉ vivant."""

    uuid = serializers.UUIDField()
    title = serializers.CharField()
    captured_at = serializers.DateTimeField()
    situation = serializers.CharField()
    situation_uuid = serializers.UUIDField()
    context_status = serializers.ChoiceField(choices=Trace.ContextStatus.choices)
    in_proof = serializers.BooleanField(help_text="Déjà utilisée dans une preuve de ce PAÉ.")


class PortfolioOutcomeSerializer(OutcomeRefSerializer):
    """Schéma d'un AC dans le détail d'un PAÉ (la réponse est construite par ``get_outcomes``)."""

    proof_count = serializers.IntegerField(read_only=True)
    validated_proof_count = serializers.IntegerField(read_only=True)
    strength = serializers.ChoiceField(
        choices=[("none", "Non prouvé"), ("weak", "Faible"), ("medium", "Moyen"), ("strong", "Fort")],
        read_only=True,
        help_text="Degré de preuve : 1 preuve validée, faible ; 2 ou 3, moyen ; 4 ou plus, fort.",
    )
    traces = OutcomeTraceSerializer(many=True, read_only=True)
    current = AssessedSerializer(read_only=True, allow_null=True)
    validations = AssessedSerializer(many=True, read_only=True)
    positioning = PositionedSerializer(read_only=True, allow_null=True)
    axes = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta(OutcomeRefSerializer.Meta):
        fields = [
            *OutcomeRefSerializer.Meta.fields,
            "proof_count",
            "validated_proof_count",
            "strength",
            "traces",
            "current",
            "validations",
            "positioning",
            "axes",
        ]
        read_only_fields = fields


class PortfolioDetailSerializer(PortfolioSerializer):
    """PAÉ : AC ouverts (avec le nombre de preuves) et CE de la compétence."""

    outcomes = serializers.SerializerMethodField()
    components = ComponentRefSerializer(source="competence.components", many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta(PortfolioSerializer.Meta):
        fields = [*PortfolioSerializer.Meta.fields, "outcomes", "components", "can_edit"]
        read_only_fields = fields

    @extend_schema_field(PortfolioOutcomeSerializer(many=True))
    def get_outcomes(self, obj: Portfolio) -> list[dict[str, Any]]:
        counts: dict[Any, int] = {}
        validated: dict[Any, int] = {}
        for proof in self._proofs(obj):
            for outcome in proof.outcomes.all():
                counts[outcome.pk] = counts.get(outcome.pk, 0) + 1
                if proof.state == Proof.State.VALIDATED:
                    validated[outcome.pk] = validated.get(outcome.pk, 0) + 1
        outcomes = list(open_outcomes(obj, self.get_level(obj)))
        progress = outcome_progress(obj.student_id, [o.pk for o in outcomes])
        traces = self._traces_by_outcome(obj, [o.pk for o in outcomes])
        rows = []
        for outcome in outcomes:
            state = progress[outcome.pk]
            rows.append(
                {
                    **OutcomeRefSerializer(outcome).data,
                    "proof_count": counts.get(outcome.pk, 0),
                    "validated_proof_count": validated.get(outcome.pk, 0),
                    "strength": proof_strength(validated.get(outcome.pk, 0)),
                    "traces": traces.get(outcome.pk, []),
                    "current": AssessedSerializer(state["current"]).data if state["current"] else None,
                    "validations": AssessedSerializer(state["validations"], many=True).data,
                    "positioning": PositionedSerializer(state["positioning"]).data if state["positioning"] else None,
                    "axes": state["axes"],
                }
            )
        return rows

    def _traces_by_outcome(self, obj: Portfolio, outcome_ids: list[Any]) -> dict[Any, list[dict[str, Any]]]:
        """PAÉ vivant : sous chaque AC, les traces que l'étudiant y a reliées, des plus récentes aux plus anciennes.
        Seules celles que le lecteur peut voir (périmètre des traces)."""
        request = self.context.get("request")
        if request is None:
            return {}
        qs = (
            Trace.objects.alive()
            .filter(owner_id=obj.student_id, outcomes__in=outcome_ids)
            .select_related("situation")
            .prefetch_related("outcomes")
            .distinct()
            .order_by("-captured_at")
        )
        used = {t.pk for p in self._proofs(obj) for t in p.alive_traces()}
        wanted = set(outcome_ids)
        rows: dict[Any, list[dict[str, Any]]] = {}
        for trace in scope_queryset(request.user, qs):
            row = {
                "uuid": trace.pk,
                "title": trace.title,
                "captured_at": trace.captured_at,
                "situation": trace.situation.title,
                "situation_uuid": trace.situation_id,
                "context_status": trace.context_status,
                "in_proof": trace.pk in used,
            }
            for outcome in trace.outcomes.all():
                if outcome.pk in wanted:
                    rows.setdefault(outcome.pk, []).append(OutcomeTraceSerializer(row).data)
        return rows

    def get_can_edit(self, obj: Portfolio) -> bool:
        request = self.context.get("request")
        return bool(request and obj.student_id == request.user.pk)


class ProofEventSerializer(serializers.ModelSerializer[ProofEvent]):
    """Une étape du circuit : soumission, retrait, validation ou renvoi, avec son auteur et son commentaire."""

    actor = TraceOwnerSerializer(read_only=True)

    class Meta:
        model = ProofEvent
        fields = ["uuid", "kind", "actor", "comment", "created_at"]
        read_only_fields = fields


class SnapshotTraceSerializer(serializers.Serializer[dict[str, Any]]):
    uuid = serializers.UUIDField()
    title = serializers.CharField()
    situation = serializers.CharField()
    captured_at = serializers.DateTimeField()
    body = serializers.CharField(allow_blank=True)
    url = serializers.CharField(allow_blank=True)
    contextualization = serializers.DictField(child=serializers.CharField(allow_blank=True))
    files = serializers.ListField(child=serializers.CharField())


class SnapshotRefSerializer(serializers.Serializer[dict[str, Any]]):
    code = serializers.CharField()
    text = serializers.CharField()


class ProofSnapshotSerializer(serializers.Serializer[dict[str, Any]]):
    """La preuve telle qu'elle a été soumise."""

    title = serializers.CharField()
    analysis = ProofAnalysisSerializer()
    outcomes = SnapshotRefSerializer(many=True)
    components = SnapshotRefSerializer(many=True)
    traces = SnapshotTraceSerializer(many=True)


class ProofHistoryEntrySerializer(ProofEventSerializer):
    """Étape du circuit, avec l'instantané figé à la soumission (vide pour les autres étapes)."""

    snapshot = serializers.SerializerMethodField()

    class Meta(ProofEventSerializer.Meta):
        fields = [*ProofEventSerializer.Meta.fields, "snapshot"]
        read_only_fields = fields

    @extend_schema_field(ProofSnapshotSerializer(allow_null=True))
    def get_snapshot(self, obj: ProofEvent) -> dict[str, Any] | None:
        return obj.snapshot or None


class ReviewSerializer(serializers.Serializer[dict[str, Any]]):
    decision = serializers.ChoiceField(choices=PROOF_REVIEW_DECISIONS)
    comment = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")


class RevokeSerializer(serializers.Serializer[dict[str, Any]]):
    comment = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")


class ProofSerializer(serializers.ModelSerializer[Proof]):
    """Preuve telle qu'on la lit, avec ses traces et les SAÉ dont elle est issue."""

    portfolio = serializers.UUIDField(source="portfolio_id", read_only=True)
    competence = CompetenceRefSerializer(source="portfolio.competence", read_only=True)
    student = TraceOwnerSerializer(source="portfolio.student", read_only=True)
    traces = serializers.SerializerMethodField()
    situations = serializers.SerializerMethodField()
    outcomes = OutcomeRefSerializer(many=True, read_only=True)
    components = ComponentRefSerializer(many=True, read_only=True)
    analysis = ProofAnalysisSerializer(read_only=True)
    status = serializers.ChoiceField(choices=Proof.Status.choices, read_only=True)
    events = ProofEventSerializer(many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_submit = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()
    can_review = serializers.SerializerMethodField()
    can_revoke = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = Proof
        fields = [
            "uuid",
            "portfolio",
            "competence",
            "student",
            "title",
            "state",
            "state_changed_at",
            "events",
            "traces",
            "situations",
            "outcomes",
            "components",
            "analysis",
            "status",
            "order",
            "created_at",
            "updated_at",
            "can_edit",
            "can_submit",
            "can_withdraw",
            "can_review",
            "can_revoke",
            "can_delete",
        ]
        read_only_fields = fields

    def _own(self, obj: Proof) -> bool:
        request = self.context.get("request")
        return bool(request and obj.portfolio.student_id == request.user.pk)

    def get_can_submit(self, obj: Proof) -> bool:
        return self._own(obj) and obj.is_editable

    def get_can_withdraw(self, obj: Proof) -> bool:
        return self._own(obj) and obj.state == Proof.State.SUBMITTED

    def get_can_review(self, obj: Proof) -> bool:
        request = self.context.get("request")
        if request is None or obj.state != Proof.State.SUBMITTED or self._own(obj):
            return False
        return bool(getattr(obj, "in_review_team", False))  # annoté par la vue

    def get_can_revoke(self, obj: Proof) -> bool:
        if obj.state != Proof.State.VALIDATED or self._own(obj):
            return False
        return bool(getattr(obj, "in_review_team", False))  # annoté par la vue

    def get_can_delete(self, obj: Proof) -> bool:
        return self._own(obj) and not obj.events.all()

    @extend_schema_field(TraceSerializer(many=True))
    def get_traces(self, obj: Proof) -> Any:
        return TraceSerializer(obj.alive_traces(), many=True, context=self.context).data

    @extend_schema_field(SituationRefSerializer(many=True))
    def get_situations(self, obj: Proof) -> Any:
        """SAÉ dont la preuve est issue, déduites de ses traces, dans l'ordre des traces."""
        seen: dict[Any, Situation] = {}
        for trace in obj.alive_traces():
            seen.setdefault(trace.situation_id, trace.situation)
        return SituationRefSerializer(list(seen.values()), many=True).data

    def get_can_edit(self, obj: Proof) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.has_perm("pae.change_proof", obj))


class _OwnTrace(serializers.SlugRelatedField[Trace]):
    """Une trace visible de l'étudiant connecté, qui lui appartient."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(slug_field="uuid", **kwargs)

    def get_queryset(self) -> Any:
        user = self.context["request"].user
        return scope_queryset(user, Trace.objects.alive().filter(owner=user))


class _ProofWriteMixin(serializers.ModelSerializer[Proof]):
    title = serializers.CharField(max_length=200, required=False)
    traces = _OwnTrace(many=True, required=False)
    analysis = ProofAnalysisSerializer(required=False)
    outcomes = serializers.SlugRelatedField[LearningOutcome](
        slug_field="uuid", many=True, required=False, queryset=LearningOutcome.objects.select_related("level")
    )
    components = serializers.PrimaryKeyRelatedField[EssentialComponent](
        many=True, required=False, queryset=EssentialComponent.objects.all()
    )

    def _portfolio(self, attrs: dict[str, Any]) -> Portfolio:
        return cast(Portfolio, attrs.get("portfolio") or cast(Proof, self.instance).portfolio)

    def validate_traces(self, value: list[Trace]) -> list[Trace]:
        if not value:
            raise serializers.ValidationError("Choisissez au moins une trace.")
        if len({t.pk for t in value}) != len(value):
            raise serializers.ValidationError("Chaque trace ne figure qu'une fois dans la preuve.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        portfolio = self._portfolio(attrs)
        if "outcomes" in attrs:
            allowed = set(open_outcomes(portfolio, student_level(portfolio.student)).values_list("pk", flat=True))
            if any(o.pk not in allowed for o in attrs["outcomes"]):
                raise serializers.ValidationError({"outcomes": "Choisissez des AC ouverts de la compétence de ce PAÉ."})
        if "components" in attrs and any(c.competence_id != portfolio.competence_id for c in attrs["components"]):
            raise serializers.ValidationError({"components": "Choisissez des CE de la compétence de ce PAÉ."})
        if "analysis" in attrs:
            attrs["analysis"] = {q: attrs["analysis"].get(q, "").strip() for q in PROVE_QUESTIONS}
        return attrs

    def _save_traces(self, proof: Proof, traces: list[Trace] | None) -> None:
        if traces is None:
            return
        proof.links.all().delete()
        ProofTrace.objects.bulk_create(ProofTrace(proof=proof, trace=t, order=i) for i, t in enumerate(traces))

    def update(self, instance: Proof, validated_data: dict[str, Any]) -> Proof:
        traces = validated_data.pop("traces", None)
        proof = super().update(instance, validated_data)
        self._save_traces(proof, traces)
        return proof

    def to_representation(self, instance: Proof) -> dict[str, Any]:
        fresh = (
            Proof.objects.select_related("portfolio__student", "portfolio__competence")
            .prefetch_related("links__trace__situation", "events__actor")
            .get(pk=instance.pk)
        )
        return ProofSerializer(fresh, context=self.context).data


class _OwnPortfolio(serializers.PrimaryKeyRelatedField[Portfolio]):
    def get_queryset(self) -> Any:
        user = self.context["request"].user
        return Portfolio.objects.filter(student=user)


class ProofCreateSerializer(_ProofWriteMixin):
    """Ajout d'une preuve : une ou plusieurs de ses traces, dans un de ses PAÉ."""

    portfolio = _OwnPortfolio()
    traces = _OwnTrace(many=True)

    class Meta:
        model = Proof
        fields = ["portfolio", "title", "traces", "outcomes", "components", "analysis"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Sans titre, celui de la première trace ; sans AC ni CE indiqués, ceux des traces qui relèvent de ce PAÉ.
        portfolio, traces = attrs["portfolio"], attrs["traces"]
        attrs.setdefault("title", traces[0].title)
        if "outcomes" not in attrs:
            opened = open_outcomes(portfolio, student_level(portfolio.student))
            attrs["outcomes"] = list(opened.filter(traces__in=traces).distinct())
        if "components" not in attrs:
            attrs["components"] = list(
                EssentialComponent.objects.filter(traces__in=traces, competence=portfolio.competence_id).distinct()
            )
        return super().validate(attrs)

    def create(self, validated_data: dict[str, Any]) -> Proof:
        traces = validated_data.pop("traces")
        portfolio = validated_data["portfolio"]
        last = portfolio.proofs.aggregate(m=Max("order"))["m"]
        validated_data["order"] = 0 if last is None else last + 1
        proof = super().create(validated_data)
        self._save_traces(proof, traces)
        return proof


class ProofUpdateSerializer(_ProofWriteMixin):
    """Modification : titre, traces, AC, CE, analyse et ordre. Le PAÉ ne change pas."""

    class Meta:
        model = Proof
        fields = ["title", "traces", "outcomes", "components", "analysis", "order"]
