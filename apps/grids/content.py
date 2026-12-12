"""Contenu d'une version de grille, validé avant toute écriture.

- ``criteria`` : critères transversaux (``transversal``) et critères propres à la SAÉ (``specific``, 3 au plus) ;
- ``dimensions`` : comment lire chaque AC (production, autonomie, explication, preuve) ;
- ``observables`` : critères observables, AC par AC (code de l'AC).

Chaque critère a une clé stable d'une version à l'autre (on suit un critère dans le temps) et un mode de notation :
observé ou non (``binary``), les 4 niveaux (``levels``) ou un curseur (``scale``, avec bornes et libellés).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from rest_framework import serializers

MODES = [("binary", "Observé ou non"), ("levels", "Les 4 niveaux"), ("scale", "Curseur")]
BLOCKS = [("transversal", "Critère transversal"), ("specific", "Critère propre à la SAÉ")]
LEVEL_KEYS = ("nacq", "in_progress", "acquired", "exceeded")  # comme apps.pae.models.Level
MAX_SPECIFIC = 3
KEY = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")


class GridDescriptorsSerializer(serializers.Serializer[dict[str, str]]):
    """Ce qu'on observe à chacun des 4 niveaux (facultatif, niveau par niveau)."""

    nacq = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")
    in_progress = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")
    acquired = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")
    exceeded = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")


class GridScaleSerializer(serializers.Serializer[dict[str, Any]]):
    """Curseur sur une droite : ses bornes et les libellés de ses extrémités."""

    min = serializers.IntegerField(min_value=0, max_value=1000, default=0)
    max = serializers.IntegerField(min_value=1, max_value=1000, default=10)
    min_label = serializers.CharField(max_length=120)
    max_label = serializers.CharField(max_length=120)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["max"] <= attrs["min"]:
            raise serializers.ValidationError({"max": "La borne haute doit dépasser la borne basse."})
        return attrs


class GridExpectedSerializer(serializers.Serializer[dict[str, str]]):
    """Attendu « acquis » selon le niveau de compétence (1, 2, 3)."""

    level_1 = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")
    level_2 = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")
    level_3 = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")


class _Keyed(serializers.Serializer[dict[str, Any]]):
    key = serializers.CharField(max_length=40)
    # Clé « label » du JSON : le nom masque l'attribut Field.label, sans effet (DRF retire les champs déclarés).
    label = serializers.CharField(max_length=120)  # type: ignore[assignment]

    def validate_key(self, value: str) -> str:
        if not KEY.match(value):
            raise serializers.ValidationError("Clé : lettres minuscules, chiffres, « - » ou « _ ».")
        return value


class _Rated(_Keyed):
    mode = serializers.ChoiceField(choices=MODES, default="levels")
    descriptors = GridDescriptorsSerializer(required=False)
    scale = GridScaleSerializer(required=False, allow_null=True, default=None)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["mode"] == "scale" and not attrs.get("scale"):
            raise serializers.ValidationError({"scale": "Un curseur a des bornes et des libellés à ses extrémités."})
        if attrs["mode"] != "scale":
            attrs["scale"] = None
        attrs["descriptors"] = _levels(attrs.get("descriptors"))
        return attrs


class GridCriterionSerializer(_Rated):
    question = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")
    block = serializers.ChoiceField(choices=BLOCKS, default="transversal")
    expected = GridExpectedSerializer(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        given = attrs.get("expected") or {}
        attrs["expected"] = {k: given.get(k, "") for k in ("level_1", "level_2", "level_3")}
        return attrs


class GridDimensionSerializer(_Keyed):
    question = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")
    descriptors = GridDescriptorsSerializer(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs["descriptors"] = _levels(attrs.get("descriptors"))
        return attrs


class GridObservableSerializer(_Rated):
    pass


class GridOutcomeObservablesSerializer(serializers.Serializer[dict[str, Any]]):
    outcome = serializers.CharField(max_length=20, help_text="Code de l'AC, par exemple AC11.01.")
    criteria = GridObservableSerializer(many=True)


class GridContentSerializer(serializers.Serializer[dict[str, Any]]):
    criteria = GridCriterionSerializer(many=True, required=False, default=list)
    dimensions = GridDimensionSerializer(many=True, required=False, default=list)
    observables = GridOutcomeObservablesSerializer(many=True, required=False, default=list)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        errors: dict[str, str] = {}
        if dup := _duplicate(c["key"] for c in attrs["criteria"]):
            errors["criteria"] = f"La clé « {dup} » sert deux fois."
        elif sum(c["block"] == "specific" for c in attrs["criteria"]) > MAX_SPECIFIC:
            errors["criteria"] = f"Au plus {MAX_SPECIFIC} critères propres à la SAÉ."
        if dup := _duplicate(d["key"] for d in attrs["dimensions"]):
            errors["dimensions"] = f"La clé « {dup} » sert deux fois."
        if dup := _duplicate(o["outcome"] for o in attrs["observables"]):
            errors["observables"] = f"L'AC {dup} apparaît deux fois."
        else:
            for group in attrs["observables"]:
                if dup := _duplicate(c["key"] for c in group["criteria"]):
                    errors["observables"] = f"{group['outcome']} : la clé « {dup} » sert deux fois."
                    break
        known = self.context.get("outcome_codes")
        if "observables" not in errors and known is not None:
            unknown = [o["outcome"] for o in attrs["observables"] if o["outcome"] not in known]
            if unknown:
                errors["observables"] = f"AC inconnu dans le référentiel du département : {', '.join(unknown)}."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


def _levels(given: dict[str, str] | None) -> dict[str, str]:
    return {k: (given or {}).get(k, "") for k in LEVEL_KEYS}


def _duplicate(values: Iterable[str]) -> str | None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            return value
        seen.add(value)
    return None


def clean_content(data: Any, outcome_codes: set[str] | None = None) -> dict[str, Any]:
    """Contenu validé et complété (valeurs par défaut), prêt à enregistrer ; lève ``ValidationError`` sinon."""
    serializer = GridContentSerializer(data=data, context={"outcome_codes": outcome_codes})
    serializer.is_valid(raise_exception=True)
    return _plain(serializer.validated_data)


def _plain(value: Any) -> Any:
    """Les OrderedDict de DRF en dict ordinaires, pour le JSON."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value
