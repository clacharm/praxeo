"""Garde global : aucune vue de l'API ne contourne le filtre de périmètre."""

from __future__ import annotations

import pytest

from apps.authz.guard import unscoped_api_views

pytestmark = [pytest.mark.security]


def test_toutes_les_vues_sont_filtrees():
    assert unscoped_api_views() == []


def test_garde_accepte_les_vues_filtrees():
    assert unscoped_api_views("tests.authz.urls_testapp") == []


def test_garde_detecte_une_vue_non_filtree():
    offenders = unscoped_api_views("tests.authz.urls_leaky")
    assert offenders == ["api/v1/leak → tests.authz.testapp.api.LeakyView"]
