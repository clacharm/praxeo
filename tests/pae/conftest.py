import pytest

from tests.pae.world import World, build_world


@pytest.fixture
def world(promo) -> World:
    return build_world(promo)
