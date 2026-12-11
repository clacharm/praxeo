"""Synchronisation d'un département depuis ScoDoc 9 : étudiants, semestres, parcours, groupes, inscriptions.

Lecture seule côté ScoDoc. L'écriture est celle de l'import CSV (``write_rows``) : idempotente, un
étudiant retrouvé par son NIP, une inscription par (étudiant, semestre). Différences avec le CSV :

- un étudiant inutilisable (NIP invalide, identifiant pris…) est écarté et signalé, les autres sont écrits ;
- les inscriptions venues de ScoDoc dont l'étudiant n'est plus inscrit sont archivées, sauf dans un
  semestre que ScoDoc renvoie vide (réponse douteuse : on n'archive pas toute une promotion).

Tout est lu avant d'écrire : une erreur ScoDoc en cours de lecture n'écrit rien.
"""

from __future__ import annotations

import datetime
import logging
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.models import User
from apps.organization.importer import (
    ImportFileError,
    ImportReport,
    Row,
    check_rows,
    identity_problems,
    resolve_programme,
    write_rows,
)
from apps.organization.models import Enrollment, Group

from ..models import Connector, SyncRun
from .client import ScoDocClient, ScoDocError

logger = logging.getLogger(__name__)

# Clés d'e-mail selon la version de ScoDoc et le réglage du département (reprises de MonStage).
EMAIL_KEYS = ("email", "mail", "email_univ", "email_universitaire", "emailetu")
STALE_AFTER = datetime.timedelta(hours=1)


class SyncAlreadyRunning(Exception):
    """Une synchronisation de ce connecteur est déjà en cours."""


@dataclass
class FormSemester:
    id: int
    title: str
    number: int
    start_year: int
    track: str
    students: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class SyncReport(ImportReport):
    formsemestres: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)  # étudiants écartés : nom et motifs, jamais le NIP
    warnings: list[str] = field(default_factory=list)


# --- Lecture des réponses ScoDoc (fonctions pures) ---------------------------------------------


def start_year_of(fs: dict[str, Any]) -> int:
    """Année de début de l'année universitaire du formsemestre (rentrée en août ou après)."""
    iso = str(fs.get("date_debut_iso") or "")
    if not iso and (fr := str(fs.get("date_debut") or "")):
        day, _, rest = fr.partition("/")
        month, _, year = rest.partition("/")
        iso = f"{year}-{month}-{day}"
    try:
        start = datetime.date.fromisoformat(iso[:10])
    except ValueError:
        if isinstance(fs.get("annee_scolaire"), int):
            return int(fs["annee_scolaire"])
        raise ScoDocError(f"Formsemestre {fs.get('id')} sans date de début lisible.") from None
    return start.year if start.month >= 8 else start.year - 1


def track_of(fs: dict[str, Any], known: set[str]) -> str:
    """Code de parcours ScoDoc : l'unique parcours du formsemestre, sinon un code cité dans le titre
    (codes des parcours du formsemestre, ou connus du référentiel et du connecteur)."""
    parcours = [p for p in fs.get("parcours") or [] if isinstance(p, dict)]
    if len(parcours) == 1:
        return str(parcours[0].get("code") or "").upper()
    codes = known | {str(p.get("code")) for p in parcours if p.get("code")}
    title = str(fs.get("titre_num") or fs.get("titre") or "").upper()
    for code in sorted(codes, key=len, reverse=True):
        if re.search(rf"\b{re.escape(code.upper())}\b", title):
            return code.upper()
    return ""


def groups_of(student: dict[str, Any]) -> dict[str, str]:
    """Groupes nommés → type (TD, TP, autre). Ignore la partition par défaut et les groupes « DEM… »."""
    result: dict[str, str] = {}
    for g in student.get("groups") or []:
        if not isinstance(g, dict):
            continue
        partition = str(g.get("partition_name") or "").strip()
        name = str(g.get("group_name") or "").strip()
        if not partition or not name or name.upper().startswith("DEM"):
            continue
        kind = {"TD": Group.Kind.TD, "TP": Group.Kind.TP}.get(partition.upper(), Group.kind_from_name(name))
        result[name[:50]] = kind
    return result


def email_of(*records: dict[str, Any]) -> str:
    """Première adresse trouvée : à la racine, puis dans ``adresses[]`` (format long)."""
    for record in records:
        for key in EMAIL_KEYS:
            if record.get(key):
                return str(record[key]).strip()
    for record in records:
        for address in record.get("adresses") or []:
            if isinstance(address, dict):
                for key in EMAIL_KEYS:
                    if address.get(key):
                        return str(address[key]).strip()
    return ""


def student_id(student: dict[str, Any]) -> Any:
    return student.get("id") or student.get("etudid")


def label_of(student: dict[str, Any]) -> str:
    return f"{str(student.get('nom') or '').strip()} {str(student.get('prenom') or '').strip()}".strip() or "?"


# --- Lecture ------------------------------------------------------------------------------------


def fetch(client: ScoDocClient, connector: Connector, known_tracks: set[str], report: SyncReport) -> list[FormSemester]:
    """Formsemestres courants du département et leurs inscrits (formats court et long fusionnés)."""
    result = []
    for fs in client.current_formsemestres(connector.remote_department):
        fs_id = fs.get("id") or fs.get("formsemestre_id")
        number = fs.get("semestre_id")
        title = str(fs.get("titre_num") or fs.get("titre") or fs_id)
        if not isinstance(fs_id, int) or not isinstance(number, int) or not 1 <= number <= 6:
            report.warnings.append(f"Formsemestre « {title} » ignoré : numéro de semestre hors de 1 à 6.")
            continue
        sem = FormSemester(fs_id, title, number, start_year_of(fs), track_of(fs, known_tracks))
        short = client.students(fs_id)
        long_by_id = {student_id(s): s for s in client.students(fs_id, long=True)}
        sem.students = [{**s, "_long": long_by_id.get(student_id(s), {})} for s in short]
        result.append(sem)
    return result


# --- Synchronisation ----------------------------------------------------------------------------


def start_run(connector: Connector, *, user: User | None = None, dry_run: bool = False) -> SyncRun:
    """Ouvre une synchronisation ; refuse s'il y en a déjà une en cours (une heure au plus)."""
    SyncRun.objects.filter(
        connector=connector, status=SyncRun.Status.RUNNING, started_at__lt=timezone.now() - STALE_AFTER
    ).update(
        status=SyncRun.Status.FAILED,
        ended_at=timezone.now(),
        report={**asdict(SyncReport()), "error": "Synchronisation interrompue."},
    )
    try:
        with transaction.atomic():
            return SyncRun.objects.create(connector=connector, triggered_by=user, dry_run=dry_run)
    except IntegrityError:
        raise SyncAlreadyRunning("Une synchronisation de ce connecteur est déjà en cours.") from None


def _finish(run: SyncRun, status: str, report: dict[str, Any]) -> SyncRun:
    run.status, run.report, run.ended_at = status, report, timezone.now()
    run.save(update_fields=["status", "report", "ended_at"])
    return run


def execute_run(run: SyncRun) -> SyncRun:
    """Exécute la synchronisation ouverte par ``start_run`` et consigne son rapport."""
    connector = run.connector
    report = SyncReport(dry_run=run.dry_run)
    try:
        credentials = connector.credentials()
        if credentials is None:
            raise ImportFileError(
                f"Identifiants absents : définir {connector.secret_ref}_USERNAME et {connector.secret_ref}_PASSWORD."
            )
        programme = resolve_programme(connector.department)
        tracks = {t.code: t for t in programme.tracks.all()}
        known = set(tracks) | set(connector.track_map)
        with ScoDocClient(connector.base_url, *credentials) as client:
            semesters = fetch(client, connector, known, report)
        _apply(connector, programme, tracks, semesters, report)
    except (ScoDocError, ImportFileError) as exc:
        return _finish(run, SyncRun.Status.FAILED, {**asdict(report), "error": str(exc)})
    except Exception:
        logger.exception("Synchronisation ScoDoc %s : erreur inattendue", run.uuid)
        return _finish(
            run, SyncRun.Status.FAILED, {**asdict(report), "error": "Erreur inattendue (voir les journaux)."}
        )
    return _finish(run, SyncRun.Status.SUCCESS, asdict(report))


def _apply(
    connector: Connector, programme: Any, tracks: dict[str, Any], semesters: list[FormSemester], report: SyncReport
) -> None:
    rows_by_key: dict[tuple[int, str, int], Row] = {}  # (année, NIP, semestre) → ligne
    labels: dict[int, str] = {}
    skipped_nips: set[str] = set()
    archive: dict[int, set[int]] = defaultdict(set)  # année → semestres à archiver
    line = 0
    for sem in semesters:
        scodoc_track = sem.track
        track = connector.track_map.get(scodoc_track, scodoc_track) if scodoc_track else ""
        if track and track not in tracks:
            report.warnings.append(
                f"« {sem.title} » : parcours {scodoc_track} sans correspondance dans le référentiel."
            )
            track = ""
        report.formsemestres.append(
            {
                "title": sem.title,
                "semester": sem.number,
                "year": f"{sem.start_year}-{sem.start_year + 1}",
                "students": len(sem.students),
                "track": track or None,
            }
        )
        if sem.students:
            archive[sem.start_year].add(sem.number)
        else:
            report.warnings.append(f"« {sem.title} » : aucun inscrit renvoyé, rien n'y est archivé.")
        for student in sem.students:
            nip = str(student.get("code_nip") or "").strip()
            last, first = str(student.get("nom") or "").strip(), str(student.get("prenom") or "").strip()
            email = email_of(student, student["_long"])
            problems = identity_problems(nip, last, first, email)
            if problems:
                report.skipped.append({"student": label_of(student), "reasons": problems})
                if nip:
                    skipped_nips.add(nip)
                continue
            groups = groups_of(student)
            key = (sem.start_year, nip, sem.number)
            if key in rows_by_key:  # inscrit dans deux formsemestres de même numéro : on réunit les groupes
                row = rows_by_key[key]
                row.kinds.update(groups)
                row.groups = sorted(row.kinds)
                continue
            line += 1
            labels[line] = label_of(student)
            rows_by_key[key] = Row(line, nip, last, first, email, sem.number, sorted(groups), track, kinds=groups)

    rows = list(rows_by_key.values())
    report.rows = len(rows) + len(report.skipped)
    rejected = {r.line: r.reasons for r in check_rows(rows, tracks)}
    for row in rows:
        if row.line in rejected:
            report.skipped.append({"student": labels[row.line], "reasons": rejected[row.line]})
            skipped_nips.add(row.nip)

    with transaction.atomic():
        for year in sorted({key[0] for key in rows_by_key} | set(archive)):
            write_rows(
                [r for (y, _, _), r in rows_by_key.items() if y == year and r.line not in rejected],
                connector.department,
                year,
                programme,
                tracks,
                source=Enrollment.Origin.SCODOC,
                report=report,
                archive_missing=True,
                archive_semesters=archive[year],
                keep=frozenset(skipped_nips),
            )
        report.applied = not report.dry_run
        if report.dry_run:
            transaction.set_rollback(True)


def sync_connector(connector: Connector, *, user: User | None = None, dry_run: bool = False) -> SyncRun:
    """Ouvre et exécute une synchronisation (commande, tests)."""
    return execute_run(start_run(connector, user=user, dry_run=dry_run))
