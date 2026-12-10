"""Réglages des tests (PostgreSQL, comme en production)."""

from __future__ import annotations

from config.settings.base import *  # noqa: F403
from config.settings.env import env

SECRET_KEY = env("DJANGO_SECRET_KEY") or "test-only-not-a-secret"
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
