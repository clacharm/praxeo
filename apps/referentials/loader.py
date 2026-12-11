"""Chargement d'un référentiel depuis un fichier YAML (en attendant l'import Orébut)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from django.db import transaction

from .models import (
    Competence,
    EssentialComponent,
    LearningOutcome,
    Level,
    ProfessionalSituation,
    Programme,
    Source,
    Track,
)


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


def _national(model: type[Any], where: str, **lookup: Any) -> None:
    """Refuse d'écraser un ajout local : l'import national ne touche qu'aux éléments nationaux."""
    if model._default_manager.filter(source=Source.LOCAL, **lookup).exists():
        label = model._meta.verbose_name
        raise ReferentialError(
            f"{where} : le fichier redéfinit un(e) {label} ajouté(e) localement ({_describe(lookup)}). "
            "Renommez ou supprimez l'ajout local avant l'import."
        )


def _describe(lookup: dict[str, Any]) -> str:
    return ", ".join(f"{k} {v}" for k, v in lookup.items() if not hasattr(v, "pk"))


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
        _national(Track, "parcours", programme=programme, code=_req(t, "code", "parcours"))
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
        competence_track: Track | None = tracks.get(track_code) if track_code else None
        _national(Competence, where, programme=programme, number=_req(c, "number", where), track=competence_track)
        competence, created = Competence.objects.update_or_create(
            programme=programme,
            number=_req(c, "number", where),
            track=competence_track,
            defaults={"short_name": _req(c, "short_name", where), "name": _req(c, "name", where)},
        )
        report.count("compétence", created)

        for ce in c.get("components") or []:
            _national(EssentialComponent, where, competence=competence, code=_req(ce, "code", where))
            _, created = EssentialComponent.objects.update_or_create(
                competence=competence,
                code=_req(ce, "code", where),
                defaults={"text": _req(ce, "text", where), "source": _source(ce.get("source"), Source.PN2027, where)},
            )
            report.count("CE", created)

        for order, ps in enumerate(c.get("professional_situations") or [], start=1):
            _national(ProfessionalSituation, where, competence=competence, code=_req(ps, "code", where))
            _, created = ProfessionalSituation.objects.update_or_create(
                competence=competence,
                code=ps["code"],
                defaults={
                    "text": _req(ps, "text", where),
                    "order": order,
                    "source": _source(ps.get("source"), Source.PN2027, where),
                },
            )
            report.count("situation professionnelle", created)

        for lv in _req(c, "levels", where):
            _national(Level, where, competence=competence, number=_req(lv, "number", where))
            level, created = Level.objects.update_or_create(
                competence=competence,
                number=_req(lv, "number", where),
                defaults={"name": lv.get("name") or "", "source": _source(lv.get("source"), Source.PN2027, where)},
            )
            report.count("niveau", created)
            for order, ac in enumerate(_req(lv, "outcomes", where), start=1):
                _national(LearningOutcome, where, level=level, code=_req(ac, "code", where))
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
