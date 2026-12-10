"""Rattachement d'une identité CAS à un compte existant."""

from __future__ import annotations

import logging

import pytest

from apps.authz.identity import first_attribute, resolve_cas_identity
from apps.core.models import User
from tests.factories import StudentFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.unit]


def test_identite_etudiant_par_nip():
    student = StudentFactory.create(student_number="99123456", username="import-scodoc-1")
    user = resolve_cas_identity("p99123456", {})
    assert user == student
    student.refresh_from_db()
    assert student.username == "p99123456"  # identifiant CAS retenu


def test_identite_etudiant_nip_inconnu():
    UserFactory.create(username="p99000001")  # même identifiant, mais pas d'étudiant de ce NIP
    assert resolve_cas_identity("p99000001", {}) is None


def test_identite_personnel_par_username():
    agent = UserFactory.create(username="jdupont")
    assert resolve_cas_identity("JDupont", {}) == agent


def test_identite_personnel_par_email():
    agent = UserFactory.create(username="ancien-identifiant", email="jean.dupont@example.org")
    user = resolve_cas_identity("jean.dupont", {"mail": ["Jean.Dupont@example.org"]})
    assert user == agent
    agent.refresh_from_db()
    assert agent.username == "jean.dupont"


def test_identite_email_ambigu_refuse():
    UserFactory.create(username="a1", email="partage@example.org")
    UserFactory.create(username="a2", email="partage@example.org")
    assert resolve_cas_identity("inconnu", {"mail": "partage@example.org"}) is None


@pytest.mark.security
def test_identite_inconnue_refusee_sans_creation(caplog):
    before = User.objects.count()
    with caplog.at_level(logging.WARNING, logger="apps.authz.identity"):
        assert resolve_cas_identity("p99999999", {"mail": "x@example.org"}) is None
        assert resolve_cas_identity("quelquun", {}) is None
    assert User.objects.count() == before
    # Journal sans donnée personnelle : l'identifiant n'apparaît qu'haché.
    assert "quelquun" not in caplog.text
    assert "p99999999" not in caplog.text


@pytest.mark.security
def test_identite_compte_inactif_refuse():
    UserFactory.create(username="parti", is_active=False)
    assert resolve_cas_identity("parti", {}) is None


def test_identite_vide_refusee():
    assert resolve_cas_identity("  ", {}) is None


def test_username_deja_pris_non_ecrase():
    agent = UserFactory.create(username="ancien", email="agent@example.org")
    UserFactory.create(username="nouveau")  # identifiant CAS déjà porté par un autre compte
    # Le compte « nouveau » est trouvé en premier par son username : c'est lui qui est renvoyé.
    user = resolve_cas_identity("nouveau", {"mail": "agent@example.org"})
    assert user is not None and user.username == "nouveau"
    agent.refresh_from_db()
    assert agent.username == "ancien"


def test_motif_etudiant_configurable(settings):
    settings.CAS_STUDENT_USERNAME_PATTERN = r"^e(\d{8})$"
    student = StudentFactory.create(student_number="99876543")
    assert resolve_cas_identity("e99876543", {}) == student
    assert resolve_cas_identity("p99876543", {}) is None


def test_motif_sans_groupe(settings):
    settings.CAS_STUDENT_USERNAME_PATTERN = r"^\d{8}$"
    student = StudentFactory.create(student_number="99555555")
    assert resolve_cas_identity("99555555", {}) == student


def test_premier_attribut():
    assert first_attribute({"mail": [], "email": ["a@example.org"]}, "mail", "email") == "a@example.org"
    assert first_attribute({"name": " Dupont "}, "sn", "name") == "Dupont"
    assert first_attribute(None, "mail") == ""
