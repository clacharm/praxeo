#!/usr/bin/env python
"""Point d'entrée des commandes d'administration Django."""

from __future__ import annotations

import os
import sys


def main() -> None:
    """Lance la commande Django demandée (réglages de développement par défaut)."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
