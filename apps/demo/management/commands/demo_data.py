from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.demo.builder import DemoError, build_demo


class Command(BaseCommand):
    help = "Construit la base de démonstration (développement seulement, rejouable)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--operateur",
            dest="operator",
            help="Compte existant qui présente la démo : devient super-utilisateur et directeur des études.",
        )

    def handle(self, *args: Any, operator: str | None = None, **options: Any) -> None:
        try:
            report = build_demo(operator)
        except DemoError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(str(report)))
        self.stdout.write(
            "Comptes d'équipe (sans mot de passe, via « Changer de compte (dév.) ») : "
            "demo.direction, demo.sae101, demo.sae102, demo.verifier, demo.referent."
        )
