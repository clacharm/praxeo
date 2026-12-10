import pytest
from django.core.files.uploadedfile import SimpleUploadedFile


@pytest.fixture(autouse=True)
def protected_media(settings, tmp_path):
    """Chaque test écrit dans un dossier temporaire, jamais dans var/."""
    settings.STORAGES = {
        **settings.STORAGES,
        "protected": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": str(tmp_path)}},
    }
    return tmp_path  # Django réinitialise les stockages quand STORAGES change


@pytest.fixture
def upload():
    def make(data: bytes, name: str = "fichier.bin") -> SimpleUploadedFile:
        return SimpleUploadedFile(name, data)

    return make
