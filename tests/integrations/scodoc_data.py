"""Réponses ScoDoc 9 enregistrées, rendues factices (NIP 99…, adresses example.org).

Formes reprises de la documentation de l'API et du client de MonStage en production :
formsemestres courants, inscrits au format court (groupes) et long (``adresses[]``).
"""

from __future__ import annotations

import copy
from typing import Any

BASE = "https://scodoc.example.org/ScoDoc"


def _fs(fs_id: int, number: int, title: str, parcours: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": fs_id,
        "formsemestre_id": fs_id,
        "semestre_id": number,
        "titre": title,
        "titre_num": f"{title} semestre {number}",
        "annee_scolaire": 2026,
        "date_debut": "01/09/2026",
        "date_debut_iso": "2026-09-01",
        "date_fin": "31/01/2027",
        "date_fin_iso": "2027-01-31",
        "etat": True,
        "modalite": "FI",
        "departement": {"acronym": "GEII", "id": 1},
        "parcours": parcours,
    }


PARCOURS = [
    {"code": "AII", "libelle": "Automatisme et informatique industrielle", "numero": 0},
    {"code": "ESE", "libelle": "Électronique et systèmes embarqués", "numero": 1},
    {"code": "EME", "libelle": "Électricité et maîtrise de l'énergie", "numero": 2},
]

FORMSEMESTRES = [
    _fs(101, 1, "BUT GEII", []),
    _fs(103, 3, "BUT GEII ESE", [PARCOURS[1]]),
    _fs(104, 3, "BUT GEII AII", PARCOURS),
]

DEFAULT = {"partition_name": None, "group_name": "", "partition_id": 1, "group_id": 1}


def _group(partition: str, name: str, gid: int) -> dict[str, Any]:
    return {"partition_name": partition, "group_name": name, "partition_id": 10 + gid, "group_id": gid}


def _student(etudid: int, nip: str, nom: str, prenom: str, groups: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": etudid,
        "code_nip": nip,
        "code_ine": "",
        "civilite": "X",
        "nom": nom,
        "prenom": prenom,
        "groups": groups,
    }


def _long(etudid: int, email: str) -> dict[str, Any]:
    return {"id": etudid, "adresses": [{"email": email, "typeadresse": "domicile"}] if email else []}


STUDENTS: dict[int, list[dict[str, Any]]] = {
    101: [
        _student(1, "99200001", "Martin", "Alice", [DEFAULT, _group("TD", "TD1", 2), _group("TP", "TP1A", 3)]),
        _student(2, "99200002", "Durand", "Bruno", [DEFAULT, _group("TD", "TD2", 4), _group("TP", "TP2B", 5)]),
        _student(3, "", "Sansnip", "Camille", [DEFAULT]),
        _student(4, "99200004", "Petit", "Chloé", [DEFAULT, _group("TD", "TD1", 2), _group("Statut", "DEM", 6)]),
    ],
    103: [_student(5, "99200005", "Bernard", "Hugo", [DEFAULT, _group("TD", "TD31", 7)])],
    104: [_student(6, "99200006", "Richard", "Inès", [DEFAULT, _group("Projets", "Robot", 8)])],
}

LONG: dict[int, list[dict[str, Any]]] = {
    101: [
        _long(1, "alice.martin@example.org"),
        _long(2, "bruno.durand@example.org"),
        _long(3, ""),
        {"id": 4, "emailetu": "chloe.petit@example.org"},
    ],
    103: [_long(5, "hugo.bernard@example.org")],
    104: [_long(6, "ines.richard@example.org")],
}


def data() -> tuple[list[dict[str, Any]], dict[int, list[dict[str, Any]]], dict[int, list[dict[str, Any]]]]:
    """Copies modifiables des réponses."""
    return copy.deepcopy(FORMSEMESTRES), copy.deepcopy(STUDENTS), copy.deepcopy(LONG)
