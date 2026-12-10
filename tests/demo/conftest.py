import pytest


@pytest.fixture(autouse=True)
def protected_media(settings, tmp_path):
    """Les pièces jointes de la démo vont dans un dossier temporaire, jamais dans var/."""
    settings.STORAGES = {
        **settings.STORAGES,
        "protected": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": str(tmp_path)}},
    }
    return tmp_path


@pytest.fixture
def debug(settings):
    settings.DEBUG = True
