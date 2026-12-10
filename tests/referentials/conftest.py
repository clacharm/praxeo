from pathlib import Path

import pytest

from apps.referentials.loader import load_referential

GEII = Path(__file__).resolve().parents[2] / "apps" / "referentials" / "data" / "geii_pn2027.yaml"


@pytest.fixture
def geii(db):
    load_referential(GEII)
    from apps.referentials.models import Programme

    return Programme.objects.get(code="GEII", version="PN 2027")
