from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core.models import Department
from apps.organization.importer import ImportFileError, import_students


class Command(BaseCommand):
    help = "Importe les étudiants, groupes et inscriptions d'un fichier CSV ou Excel .xlsx (tout ou rien, idempotent)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("path", type=Path)
        parser.add_argument("--departement", required=True, help="Code du département (ex. GEII).")
        parser.add_argument("--annee", required=True, help="Année universitaire (ex. 2026-2027).")
        parser.add_argument("--referentiel", dest="programme_version", help="Version du référentiel (ex. « PN 2027 »).")
        parser.add_argument("--archiver-absents", action="store_true", help="Archive les inscrits absents du fichier.")
        parser.add_argument("--simulation", action="store_true", help="Vérifie et compte sans rien écrire.")

    def handle(self, *args: Any, path: Path, **options: Any) -> None:
        department = Department.objects.filter(code=options["departement"]).first()
        if department is None:
            raise CommandError(f"Département inconnu : {options['departement']}.")
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise CommandError(f"Lecture impossible : {exc}") from exc
        try:
            report = import_students(
                data,
                department,
                options["annee"],
                programme_version=options["programme_version"],
                dry_run=options["simulation"],
                archive_missing=options["archiver_absents"],
            )
        except ImportFileError as exc:
            raise CommandError(str(exc)) from exc
        if report.rejected:
            raise CommandError(str(report))
        self.stdout.write(self.style.SUCCESS(str(report)))
