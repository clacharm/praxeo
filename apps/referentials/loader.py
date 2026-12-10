"""Chargement d'un référentiel depuis un fichier YAML (en attendant l'import Orébut)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from django.db import transaction

from .models import Competence, EssentialComponent, LearningOutcome, Level, Programme, Source, Track


class ReferentialError(ValueError):
    """Fichier de référentiel invalide : rien n'est modifié."""


@dataclass
class LoadReport:
    created: dict[str, int] = field(default_factory=dict)
    updated: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, created: bool) -> None:
        bucket = self.created if created else self.updated
        bucket[kind] = bucket.get(kind, 0) + 1

    def __str__(self) -> str:
        def fmt(d: dict[str, int]) -> str:
            return ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "aucun"

        return f"Créés : {fmt(self.created)}. Mis à jour : {fmt(self.updated)}."


def _req(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data or data[key] in (None, ""):
        raise ReferentialError(f"{where} : champ « {key} » manquant.")
    return data[key]


def _source(value: str | None, default: str, where: str) -> str:
    value = value or default
    if value not in Source.values:
        raise ReferentialError(f"{where} : provenance inconnue « {value} ».")
    return value


@transaction.atomic
def load_referential(path: Path) -> LoadReport:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ReferentialError(f"Lecture impossible : {exc}") from exc
    if not isinstance(data, dict):
        raise ReferentialError("Le fichier doit décrire un programme.")

    report = LoadReport()
    p = _req(data, "programme", "racine")
    programme, created = Programme.objects.update_or_create(
        code=_req(p, "code", "programme"),
        version=_req(p, "version", "programme"),
        defaults={
            "name": _req(p, "name", "programme"),
            "status": p.get("status", Programme.Status.DRAFT),
            "notice": (p.get("notice") or "").strip(),
        },
    )
    report.count("programme", created)

    tracks: dict[str, Track] = {}
    for t in data.get("tracks") or []:
        track, created = Track.objects.update_or_create(
            programme=programme, code=_req(t, "code", "parcours"), defaults={"name": _req(t, "name", "parcours")}
        )
        tracks[track.code] = track
        report.count("parcours", created)

    for c in _req(data, "competences", "racine"):
        where = f"compétence {c.get('short_name', '?')}"
        track_code = c.get("track")
        if track_code and track_code not in tracks:
            raise ReferentialError(f"{where} : parcours « {track_code} » inconnu.")
        competence, created = Competence.objects.update_or_create(
            programme=programme,
            number=_req(c, "number", where),
            track=tracks.get(track_code) if track_code else None,
            defaults={"short_name": _req(c, "short_name", where), "name": _req(c, "name", where)},
        )
        report.count("compétence", created)

        for ce in c.get("components") or []:
            _, created = EssentialComponent.objects.update_or_create(
                competence=competence,
                code=_req(ce, "code", where),
                defaults={"text": _req(ce, "text", where), "source": _source(ce.get("source"), Source.PN2027, where)},
            )
            report.count("CE", created)

        for lv in _req(c, "levels", where):
            level, created = Level.objects.update_or_create(
                competence=competence,
                number=_req(lv, "number", where),
                defaults={"name": lv.get("name") or "", "source": _source(lv.get("source"), Source.PN2027, where)},
            )
            report.count("niveau", created)
            for order, ac in enumerate(_req(lv, "outcomes", where), start=1):
                _, created = LearningOutcome.objects.update_or_create(
                    level=level,
                    code=_req(ac, "code", where),
                    defaults={
                        "text": _req(ac, "text", where),
                        "order": order,
                        "source": _source(ac.get("source"), Source.PN2027, where),
                    },
                )
                report.count("AC", created)
    return report
