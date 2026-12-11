"""Import des étudiants, groupes et inscriptions depuis un fichier CSV ou Excel (.xlsx).

Tout ou rien : une seule ligne rejetée et rien n'est écrit. L'import est
idempotent : l'étudiant est retrouvé par son NIP, l'inscription par
(étudiant, semestre).
"""

from __future__ import annotations

import csv
import datetime
import io
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from apps.core.models import Department, User
from apps.referentials.models import Programme, Track

from .models import AcademicYear, Enrollment, Group, Semester
from .spreadsheet import xlsx_rows

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000
REQUIRED_COLUMNS = ("nip", "nom", "prenom", "semestre")
OPTIONAL_COLUMNS = ("email", "groupes", "parcours")
NIP_RE = re.compile(r"^\d{4,20}$")
YEAR_RE = re.compile(r"^(\d{4})-(\d{4})$")
GROUP_SEPARATORS = re.compile(r"[,|]")


class ImportFileError(ValueError):
    """Fichier ou paramètres inutilisables : rien n'est écrit."""


@dataclass
class RejectedLine:
    line: int
    reasons: list[str]


@dataclass
class ImportReport:
    dry_run: bool = False
    applied: bool = False
    rows: int = 0
    students_created: int = 0
    students_updated: int = 0
    enrollments_created: int = 0
    enrollments_updated: int = 0
    enrollments_unchanged: int = 0
    enrollments_archived: int = 0
    semesters_created: int = 0
    groups_created: int = 0
    rejected: list[RejectedLine] = field(default_factory=list)

    def __str__(self) -> str:
        if self.rejected:
            lines = "\n".join(f"  ligne {r.line} : {' ; '.join(r.reasons)}" for r in self.rejected)
            return f"{len(self.rejected)} ligne(s) rejetée(s), rien n'a été importé :\n{lines}"
        prefix = "Simulation (rien n'est écrit) : " if self.dry_run else ""
        return (
            f"{prefix}{self.rows} ligne(s). Étudiants : {self.students_created} créé(s), "
            f"{self.students_updated} mis à jour. Inscriptions : {self.enrollments_created} créée(s), "
            f"{self.enrollments_updated} mise(s) à jour, {self.enrollments_unchanged} inchangée(s), "
            f"{self.enrollments_archived} archivée(s). Semestres créés : {self.semesters_created}. "
            f"Groupes créés : {self.groups_created}."
        )


@dataclass
class Row:
    line: int
    nip: str
    last_name: str
    first_name: str
    email: str
    semester: int
    groups: list[str]
    track: str
    kinds: dict[str, str] = field(default_factory=dict)  # type d'un groupe s'il est connu (partition ScoDoc)


def _normalize(header: str) -> str:
    """« Prénom » → « prenom », « E-mail » → « email »."""
    text = unicodedata.normalize("NFKD", header).encode("ascii", "ignore").decode().strip().lower()
    return text.replace("-", "").replace("_", "").replace(" ", "")


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Export Excel « CSV (séparateur : point-virgule) » sous Windows.
        return data.decode("cp1252", errors="replace")


def academic_year_for(label: str) -> tuple[int, int]:
    match = YEAR_RE.fullmatch(label.strip())
    if match is None or int(match[2]) != int(match[1]) + 1:
        raise ImportFileError(f"Année universitaire invalide « {label} » : attendu par exemple 2026-2027.")
    return int(match[1]), int(match[2])


def resolve_programme(department: Department, version: str | None = None) -> Programme:
    programmes = Programme.objects.filter(code=department.code)
    if version:
        programmes = programmes.filter(version=version)
    found = list(programmes[:2])
    if not found:
        raise ImportFileError(f"Aucun référentiel {department.code}{f' {version}' if version else ''} n'est chargé.")
    if len(found) > 1:
        raise ImportFileError(f"Plusieurs référentiels {department.code} : précisez la version.")
    return found[0]


def identity_problems(nip: str, last_name: str, first_name: str, email: str) -> list[str]:
    """Défauts d'identité d'un étudiant, communs au CSV et à ScoDoc."""
    reasons = []
    if not NIP_RE.fullmatch(nip):
        reasons.append("NIP invalide (4 à 20 chiffres)")
    if not last_name:
        reasons.append("nom manquant")
    if not first_name:
        reasons.append("prénom manquant")
    if email:
        try:
            validate_email(email)
        except ValidationError:
            reasons.append("e-mail invalide")
    return reasons


def parse_csv(data: bytes) -> tuple[list[Row], list[RejectedLine]]:
    if len(data) > MAX_BYTES:
        raise ImportFileError("Fichier trop volumineux (2 Mo au plus).")
    text = _decode(data)
    first_line = text.split("\n", 1)[0]
    delimiter = ";" if ";" in first_line else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    return _parse_table((reader.line_num, values) for values in reader)


def parse_file(data: bytes) -> tuple[list[Row], list[RejectedLine]]:
    """CSV ou classeur Excel, reconnu à son contenu (un .xlsx est une archive ZIP)."""
    if data.startswith(b"PK\x03\x04"):
        if len(data) > MAX_BYTES:
            raise ImportFileError("Fichier trop volumineux (2 Mo au plus).")
        return _parse_table(xlsx_rows(data))
    return parse_csv(data)


def _parse_table(lines: Iterable[tuple[int, list[str]]]) -> tuple[list[Row], list[RejectedLine]]:
    """Lignes (numéro, cellules) : la première est l'en-tête."""
    iterator = iter(lines)
    try:
        header = [_normalize(h) for h in next(iterator)[1]]
    except StopIteration:
        raise ImportFileError("Le fichier est vide.") from None
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise ImportFileError(f"Colonne(s) manquante(s) : {', '.join(missing)}.")
    index = {name: header.index(name) for name in (*REQUIRED_COLUMNS, *OPTIONAL_COLUMNS) if name in header}

    rows: list[Row] = []
    rejected: list[RejectedLine] = []
    for line, values in iterator:
        if not any(v.strip() for v in values):
            continue
        if len(rows) + len(rejected) >= MAX_ROWS:
            raise ImportFileError(f"Trop de lignes ({MAX_ROWS} au plus).")
        if len(values) != len(header):
            rejected.append(RejectedLine(line, [f"{len(values)} colonnes au lieu de {len(header)}"]))
            continue

        def get(name: str, values: list[str] = values) -> str:
            return values[index[name]].strip() if name in index else ""

        nip, email = get("nip"), get("email")
        reasons = identity_problems(nip, get("nom"), get("prenom"), email)
        semester = get("semestre").upper().removeprefix("S")
        if not (semester.isdigit() and 1 <= int(semester) <= 6):
            reasons.append("semestre invalide (1 à 6)")
        if reasons:
            rejected.append(RejectedLine(line, reasons))
            continue
        groups = sorted({g.strip() for g in GROUP_SEPARATORS.split(get("groupes")) if g.strip()})
        rows.append(Row(line, nip, get("nom"), get("prenom"), email, int(semester), groups, get("parcours").upper()))
    return rows, rejected


def check_rows(rows: list[Row], tracks: dict[str, Track]) -> list[RejectedLine]:
    """Contrôles entre lignes et avec la base : parcours, doublons, identité, identifiant."""
    reasons: dict[int, list[str]] = defaultdict(list)
    seen: dict[tuple[str, int], int] = {}
    identity: dict[str, tuple[str, str, str, int]] = {}
    for row in rows:
        if row.track and row.track not in tracks:
            reasons[row.line].append(f"parcours inconnu « {row.track} »")
        if any(len(g) > 50 for g in row.groups):
            reasons[row.line].append("nom de groupe trop long (50 caractères au plus)")
        key = (row.nip, row.semester)
        if key in seen:
            reasons[row.line].append(f"étudiant déjà inscrit à ce semestre ligne {seen[key]}")
        seen.setdefault(key, row.line)
        ident = (row.last_name, row.first_name, row.email, row.line)
        first = identity.setdefault(row.nip, ident)
        if first[:3] != ident[:3]:
            reasons[row.line].append(f"nom, prénom ou e-mail différent de la ligne {first[3]} pour le même NIP")

    nips = {row.nip for row in rows}
    known = set(User.objects.filter(student_number__in=nips).values_list("student_number", flat=True))
    wanted = {f"p{nip}": nip for nip in nips - known}
    taken = {u.lower() for u in User.objects.filter(username__in=list(wanted)).values_list("username", flat=True)}
    for row in rows:
        if f"p{row.nip}".lower() in taken:
            reasons[row.line].append(f"identifiant p{row.nip} déjà utilisé par un autre compte")
    return [RejectedLine(line, r) for line, r in sorted(reasons.items())]


def _upsert_student(row: Row, report: ImportReport) -> User:
    user = User.objects.filter(student_number=row.nip).first()
    if user is None:
        user = User(username=f"p{row.nip}", student_number=row.nip)
        user.set_unusable_password()  # connexion par le CAS seulement
        user.last_name, user.first_name, user.email = row.last_name, row.first_name, row.email
        user.save()
        report.students_created += 1
        return user
    changes = {"last_name": row.last_name, "first_name": row.first_name}
    if row.email:  # une colonne vide n'efface pas une adresse connue
        changes["email"] = row.email
    changed = [k for k, v in changes.items() if getattr(user, k) != v]
    if changed:
        for k in changed:
            setattr(user, k, changes[k])
        user.save(update_fields=changed)
        report.students_updated += 1
    return user


def write_rows(
    rows: list[Row],
    department: Department,
    start_year: int,
    programme: Programme,
    tracks: dict[str, Track],
    *,
    source: str,
    report: ImportReport,
    archive_missing: bool,
    archive_semesters: set[int] | None = None,
    keep: frozenset[str] = frozenset(),
) -> None:
    """Écrit des lignes déjà vérifiées (à appeler dans une transaction) : comptes, semestres, groupes, inscriptions.

    Commun au CSV et à ScoDoc. ``archive_semesters`` (par défaut, ceux des lignes) borne l'archivage des
    inscriptions de cette ``source`` dont l'étudiant est absent ; ``keep`` liste des NIP à ne pas archiver
    (étudiants écartés pour un défaut de leur fiche).
    """
    end_year = start_year + 1
    year, _ = AcademicYear.objects.get_or_create(
        label=f"{start_year}-{end_year}",
        defaults={"start": datetime.date(start_year, 9, 1), "end": datetime.date(end_year, 8, 31)},
    )
    semesters: dict[int, Semester] = {}
    groups: dict[tuple[int, str], Group] = {}
    present: dict[int, set[int]] = defaultdict(set)  # semestre → étudiants présents dans le fichier
    for row in rows:
        semester = semesters.get(row.semester)
        if semester is None:
            semester, created = Semester.objects.get_or_create(
                department=department, academic_year=year, number=row.semester, defaults={"programme": programme}
            )
            semesters[row.semester] = semester
            report.semesters_created += created
        row_groups = []
        for name in row.groups:
            group = groups.get((row.semester, name))
            if group is None:
                group, created = Group.objects.get_or_create(
                    semester=semester, name=name, defaults={"kind": row.kinds.get(name) or Group.kind_from_name(name)}
                )
                groups[(row.semester, name)] = group
                report.groups_created += created
            row_groups.append(group)

        student = _upsert_student(row, report)
        present[row.semester].add(student.pk)
        track = tracks.get(row.track) if row.track else None
        enrollment, created = Enrollment.objects.get_or_create(
            student=student,
            semester=semester,
            defaults={"track": track, "status": Enrollment.Status.ACTIVE, "source": source},
        )
        if created:
            enrollment.groups.set(row_groups)
            report.enrollments_created += 1
            continue
        changed = False
        if (
            enrollment.track_id != (track.pk if track else None)
            or enrollment.status != Enrollment.Status.ACTIVE
            or enrollment.source != source
        ):
            enrollment.track = track
            enrollment.status = Enrollment.Status.ACTIVE
            enrollment.source = source
            enrollment.save(update_fields=["track", "status", "source", "updated_at"])
            changed = True
        if set(enrollment.groups.values_list("pk", flat=True)) != {g.pk for g in row_groups}:
            enrollment.groups.set(row_groups)
            changed = True
        if changed:
            report.enrollments_updated += 1
        else:
            report.enrollments_unchanged += 1

    if archive_missing:
        kept = set(User.objects.filter(student_number__in=keep).values_list("pk", flat=True)) if keep else set()
        for number in archive_semesters if archive_semesters is not None else set(semesters):
            semester = (
                semesters.get(number)
                or Semester.objects.filter(department=department, academic_year=year, number=number).first()
            )
            if semester is None:
                continue
            report.enrollments_archived += (
                Enrollment.objects.filter(semester=semester, status=Enrollment.Status.ACTIVE, source=source)
                .exclude(student__in=present[number] | kept)
                .update(status=Enrollment.Status.ARCHIVED, updated_at=timezone.now())
            )


def import_students(
    data: bytes,
    department: Department,
    academic_year: str,
    *,
    programme_version: str | None = None,
    dry_run: bool = False,
    archive_missing: bool = False,
) -> ImportReport:
    """Importe le CSV. Le rapport dit ce qui a été (ou, en simulation, aurait été) fait."""
    start_year, end_year = academic_year_for(academic_year)
    programme = resolve_programme(department, programme_version)
    report = ImportReport(dry_run=dry_run)

    rows, rejected = parse_file(data)
    report.rows = len(rows) + len(rejected)
    tracks = {t.code: t for t in programme.tracks.all()}
    rejected += check_rows(rows, tracks)
    if rejected:
        report.rejected = sorted(rejected, key=lambda r: r.line)
        return report

    with transaction.atomic():
        write_rows(
            rows,
            department,
            start_year,
            programme,
            tracks,
            source=Enrollment.Origin.CSV,
            report=report,
            archive_missing=archive_missing,
        )
        report.applied = not dry_run
        if dry_run:
            transaction.set_rollback(True)
    return report
