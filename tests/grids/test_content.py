"""Contenu d'une version de grille : clés, critères propres, modes de notation."""

from __future__ import annotations

import pytest
from rest_framework.exceptions import ValidationError

from apps.grids.content import clean_content


def errors(data, codes=None) -> str:
    with pytest.raises(ValidationError) as caught:
        clean_content(data, codes)
    return str(caught.value.detail)


def criterion(key="result", **extra):
    return {"key": key, "label": key.capitalize(), **extra}


def test_valeurs_par_defaut():
    content = clean_content({"criteria": [criterion()], "dimensions": [{"key": "production", "label": "Production"}]})
    [c] = content["criteria"]
    assert (c["mode"], c["block"], c["scale"], c["question"]) == ("levels", "transversal", None, "")
    assert c["descriptors"] == {"nacq": "", "in_progress": "", "acquired": "", "exceeded": ""}
    assert c["expected"] == {"level_1": "", "level_2": "", "level_3": ""}
    assert content["dimensions"][0]["descriptors"]["acquired"] == ""
    assert content["observables"] == []


def test_curseur():
    scale = {"min": 0, "max": 20, "min_label": "Hésitant", "max_label": "Assuré"}
    [c] = clean_content({"criteria": [criterion("oral", mode="scale", scale=scale)]})["criteria"]
    assert c["scale"] == scale
    assert "bornes" in errors({"criteria": [criterion("oral", mode="scale")]})
    assert "borne haute" in errors({"criteria": [criterion("oral", mode="scale", scale={**scale, "min": 5, "max": 3})]})
    # Hors curseur, les bornes ne sont pas gardées.
    assert clean_content({"criteria": [criterion("oral", mode="binary", scale=scale)]})["criteria"][0]["scale"] is None


def test_cles_et_limites():
    assert "Clé" in errors({"criteria": [criterion("Pas Bonne")]})
    assert "sert deux fois" in errors({"criteria": [criterion(), criterion()]})
    assert "sert deux fois" in errors({"dimensions": [{"key": "a", "label": "A"}, {"key": "a", "label": "B"}]})
    specific = [criterion(f"s{i}", block="specific") for i in range(4)]
    assert "Au plus 3" in errors({"criteria": specific})
    group = {"outcome": "AC11.01", "criteria": [criterion("a", mode="binary"), criterion("a")]}
    assert "AC11.01 : la clé" in errors({"observables": [group]})
    assert "apparaît deux fois" in errors({"observables": [{**group, "criteria": []}, {**group, "criteria": []}]})
    assert "AC inconnu" in errors({"observables": [{"outcome": "AC11.01", "criteria": []}]}, codes={"AC12.01"})
    assert clean_content({"observables": [{"outcome": "AC11.01", "criteria": []}]}, {"AC11.01"})["observables"]
