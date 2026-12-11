"""Classeurs Excel de l'import des étudiants : lecture d'un .xlsx et modèle à remplir."""

from __future__ import annotations

import datetime
import io
import zipfile
from collections.abc import Iterator

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException

from apps.referentials.models import Programme

# openpyxl lit le XML avec defusedxml quand il est installé (dépendance du projet) : ni entités
# externes ni expansion. Un test le vérifie.
MAX_COLUMNS = 30
MAX_SHEET_ROWS = 5001  # en-tête + 5000 lignes (cf. importer.MAX_ROWS)
HEADER = ["nip", "nom", "prenom", "email", "semestre", "groupes", "parcours"]
HELP = [
    ("nip", "Obligatoire. Numéro d'étudiant (code NIP de ScoDoc), 4 à 20 chiffres."),
    ("nom", "Obligatoire."),
    ("prenom", "Obligatoire."),
    ("email", "Facultatif. Adresse institutionnelle."),
    ("semestre", "Obligatoire. 1 à 6 (ou S1 à S6)."),
    ("groupes", "Facultatif. Groupes séparés par des virgules, par exemple TD1,TP1A."),
    ("parcours", "À partir du semestre 3 : code du parcours (voir la liste ci-dessous)."),
]


def _text(value: object) -> str:
    """Valeur d'une cellule telle que l'utilisateur la lit (openpyxl rend un nombre entier en ``int``)."""
    if value is None:
        return ""
    if isinstance(value, datetime.datetime | datetime.date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def xlsx_rows(data: bytes) -> Iterator[tuple[int, list[str]]]:
    """(numéro de ligne, cellules) de la première feuille, en texte, à la largeur de l'en-tête.

    Excel laisse des cellules vides à droite : on les ignore, sauf si une ligne déborde de l'en-tête
    (elle est alors rendue telle quelle, et rejetée pour son nombre de colonnes).
    """
    from .importer import ImportFileError  # import circulaire : importer utilise ce module

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError) as error:
        raise ImportFileError("Classeur Excel illisible : enregistrez-le au format .xlsx.") from error
    try:
        sheet = workbook.worksheets[0]
        width = 0
        for number, values in enumerate(sheet.iter_rows(max_col=MAX_COLUMNS, values_only=True), start=1):
            if number > MAX_SHEET_ROWS:
                raise ImportFileError("Trop de lignes (5000 au plus).")
            cells = [_text(v) for v in values]
            while cells and not cells[-1].strip():
                cells.pop()
            if number == 1:
                width = len(cells)
            elif len(cells) <= width:
                cells += [""] * (width - len(cells))
            yield number, cells
    finally:
        workbook.close()


def template(programme: Programme | None) -> bytes:
    """Modèle à remplir : en-tête, deux lignes d'exemple factices, feuille d'aide avec les parcours."""
    workbook = Workbook()
    sheet = workbook.worksheets[0]
    sheet.title = "Étudiants"
    sheet.append(HEADER)
    sheet.append(["99000001", "Exemple", "Camille", "camille.exemple@example.org", 1, "TD1,TP1A", ""])
    tracks = list(programme.tracks.order_by("code").values_list("code", "name")) if programme else []
    sheet.append(["99000002", "Exemple", "Dominique", "", 3, "TD3", tracks[0][0] if tracks else ""])
    bold, fill = Font(bold=True), PatternFill("solid", fgColor="E2E8F0")
    for cell in sheet[1]:
        cell.font, cell.fill = bold, fill
    for column, width in zip("ABCDEFG", (12, 18, 16, 32, 10, 16, 10), strict=True):
        sheet.column_dimensions[column].width = width
    sheet["A2"].number_format = sheet["A3"].number_format = "@"
    sheet.freeze_panes = "A2"

    help_sheet = workbook.create_sheet("Aide")
    help_sheet.append(["Colonne", "Contenu"])
    for row in HELP:
        help_sheet.append(list(row))
    help_sheet.append([])
    help_sheet.append(["Parcours", "Intitulé"])
    for code, name in tracks:
        help_sheet.append([code, name])
    help_sheet.append([])
    help_sheet.append(
        ["", "Supprimez les deux lignes d'exemple avant l'import. Une seule ligne en erreur : rien n'est importé."]
    )
    for row_cells in (help_sheet[1], help_sheet[len(HELP) + 3]):
        for cell in row_cells:
            cell.font = bold
    help_sheet.column_dimensions["A"].width = 12
    help_sheet.column_dimensions["B"].width = 90

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
