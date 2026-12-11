"""Export d'un PAÉ tel qu'il est : document autonome en HTML ou en Markdown.

Le contenu (AC, preuves, analyses, évaluations publiées) est rassemblé une fois dans un
dictionnaire, puis mis en forme par un gabarit. Les futures trames (J4) réutiliseront ce document.
"""

from __future__ import annotations

import datetime
import re
from typing import Any

from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.text import slugify

from apps.traces.models import Trace

from .models import Level, Portfolio, Positioning, Proof
from .services import open_outcomes, outcome_progress, student_level

PROVE_LABELS = {
    "why": "Pourquoi ce que j'ai fait est-il de qualité ?",
    "how": "Comment m'y suis-je pris ?",
    "mine": "Qu'est-ce qui montre que c'est moi qui sais le faire ?",
}
CONTEXT_LABELS = {"who": "Qui ?", "when": "Quand ?", "what": "Quoi ?", "where": "Où ?"}

FORMATS = {
    "html": ("pae/export.html", "text/html; charset=utf-8", "html"),
    "markdown": ("pae/export.md", "text/markdown; charset=utf-8", "md"),
}


def _day(value: datetime.datetime | None) -> str:
    return timezone.localtime(value).strftime("%d/%m/%Y") if value else ""


def _assessed(entry: dict[str, Any] | None) -> dict[str, Any] | None:
    if entry is None:
        return None
    return {"label": Level(entry["level"]).label, "date": _day(entry["date"]), "situation": entry["situation"]}


def portfolio_document(portfolio: Portfolio) -> dict[str, Any]:
    """Tout ce que montre la page du PAÉ, prêt à mettre en forme."""
    student = portfolio.student
    level = student_level(student)
    outcomes = list(open_outcomes(portfolio, level))
    progress = outcome_progress(student.pk, [o.pk for o in outcomes])
    proofs = list(
        Proof.objects.filter(portfolio=portfolio, trace__deleted_at__isnull=True)
        .select_related("trace__situation")
        .prefetch_related("outcomes", "components", "trace__files")
        .order_by("order", "created_at")
    )
    proven: dict[Any, list[str]] = {}
    for proof in proofs:
        for outcome in proof.outcomes.all():
            proven.setdefault(outcome.pk, []).append(proof.trace.title)

    def outcome_entry(outcome: Any) -> dict[str, Any]:
        state = progress[outcome.pk]
        positioning = state["positioning"]
        return {
            "code": outcome.code,
            "text": outcome.text,
            "level": outcome.level.number,
            "current": _assessed(state["current"]),
            "validations": [_assessed(v) for v in state["validations"]],
            "positioning": Positioning.Value(positioning["value"]).label if positioning else None,
            "axes": state["axes"],
            "proofs": proven.get(outcome.pk, []),
        }

    def proof_entry(proof: Proof) -> dict[str, Any]:
        trace: Trace = proof.trace
        return {
            "title": trace.title,
            "situation": trace.situation.title,
            "date": _day(trace.captured_at),
            "complete": proof.status == Proof.Status.COMPLETE,
            "outcomes": [{"code": o.code, "text": o.text} for o in proof.outcomes.all()],
            "components": [{"code": c.code, "text": c.text} for c in proof.components.all()],
            "analysis": [(label, (proof.analysis or {}).get(key, "").strip()) for key, label in PROVE_LABELS.items()],
            "context": [(label, (trace.context or {}).get(key, "").strip()) for key, label in CONTEXT_LABELS.items()],
            "body": trace.body.strip(),
            "url": trace.url,
            "files": [f.caption or f"fichier {i}" for i, f in enumerate(trace.files.all(), start=1)],
        }

    competence = portfolio.competence
    return {
        "student": f"{student.first_name} {student.last_name}".strip() or student.username,
        "competence": {"number": competence.number, "short_name": competence.short_name, "name": competence.name},
        "level": level,
        "exported_on": _day(timezone.now()),
        "outcomes": [outcome_entry(o) for o in outcomes],
        "proven_count": sum(1 for o in outcomes if proven.get(o.pk)),
        "components": [{"code": c.code, "text": c.text} for c in competence.components.all()],
        "proofs": [proof_entry(p) for p in proofs],
    }


def render_portfolio(portfolio: Portfolio, kind: str) -> tuple[str, str, str]:
    """(contenu, type MIME, nom de fichier) du PAÉ dans le format demandé (``html`` ou ``markdown``)."""
    template, content_type, extension = FORMATS[kind]
    document = portfolio_document(portfolio)
    content: str = str(render_to_string(template, {"doc": document}))
    if kind == "markdown":
        content = re.sub(r"\n{3,}", "\n\n", content).strip() + "\n"
    name = slugify(f"pae-{document['competence']['short_name']}-{document['student']}") or "pae"
    return content, content_type, f"{name}.{extension}"
